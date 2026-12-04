"""Build and persist user-specific geometric pointer calibration.

Ratios must use HandPointer's image-coordinate measurement: distance(thumb tip 4,
index tip 8) / max(distance(MCP 5, MCP 17), distance(wrist 0, MCP 9)).
This module is standard-library only; it does not open a camera or emit actions.
"""
import copy
import json
import math
from numbers import Real
import os
from pathlib import Path
import tempfile

VERSION = 1
MIN_SAMPLES = 20
MIN_RANGE_SPAN = .15
MAX_PROFILE_BYTES = 64 * 1024


def _number(value, field):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f'{field}必须是有效数字')
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f'{field}必须是有效数字') from exc
    if not math.isfinite(number):
        raise ValueError(f'{field}必须是有效数字')
    return number


def _quantile(values, fraction):
    position = (len(values) - 1) * fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def _samples(values, label):
    try:
        raw = list(values)
    except TypeError as exc:
        raise ValueError(f'{label}样本必须是一组距离比例') from exc
    valid = []
    for value in raw:
        try:
            number = _number(value, label)
        except ValueError:
            continue
        if number >= 0:
            valid.append(number)
    valid.sort()
    if len(valid) < MIN_SAMPLES:
        raise ValueError(f'{label}有效样本不足：需要至少 {MIN_SAMPLES} 帧，目前只有 {len(valid)} 帧，请保持手型重新采集')
    return {'count': len(valid), 'total_count': len(raw), 'discarded_count': len(raw) - len(valid),
            'min': valid[0], 'p10': _quantile(valid, .10), 'p50': _quantile(valid, .50),
            'p90': _quantile(valid, .90), 'max': valid[-1]}


def _point(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f'{label}必须包含两个图像坐标')
    point = [_number(item, label) for item in value]
    if any(not 0 <= item <= 1 for item in point):
        raise ValueError(f'{label}坐标必须在 0 到 1 之间')
    return point


def _rect(value):
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError('活动范围必须包含左、上、右、下四个坐标')
    rect = [_number(item, '活动范围') for item in value]
    left, top, right, bottom = rect
    if not 0 <= left < right <= 1 or not 0 <= top < bottom <= 1:
        raise ValueError('活动范围顺序不正确，坐标应在 0 到 1 之间且左上小于右下')
    return rect


def _separation(open_summary, pinch_summary):
    # Boundaries use the central 80% of samples rather than one lucky extreme.
    low_open = open_summary['p10']
    high_pinch = pinch_summary['p90']
    gap = low_open - high_pinch
    required = max(.08, .15 * open_summary['p50'])
    if gap < required:
        raise ValueError('张开与捏合样本分离不足：请张开拇指和食指，再让两指指尖接触；'
                         '保持相似距离和手掌方向后重新校准')
    return gap, required


def build_profile(open_ratios, pinch_ratios, *, top_left=None, bottom_right=None,
                  detector='mediapipe', camera=0):
    """Return a validated profile; inadequate or overlapping samples raise ValueError."""
    opened = _samples(open_ratios, '张开手指')
    pinched = _samples(pinch_ratios, '捏合手指')
    gap, required = _separation(opened, pinched)
    rect = [.15, .15, .85, .85]
    if (top_left is None) != (bottom_right is None):
        raise ValueError('活动范围需要同时记录左上和右下两个位置')
    calibrated_range = top_left is not None
    if calibrated_range:
        rect = _rect(_point(top_left, '左上位置') + _point(bottom_right, '右下位置'))
        if rect[2] - rect[0] < MIN_RANGE_SPAN or rect[3] - rect[1] < MIN_RANGE_SPAN:
            raise ValueError('活动范围太小，请将手掌再向两端移动一些，宽和高应至少覆盖画面的 15%')
    profile = {
        'version': VERSION, 'detector': detector, 'camera': camera,
        'pointer': {'close_ratio': pinched['p90'] + .30 * gap,
                    'release_ratio': pinched['p90'] + .70 * gap,
                    'debounce_ms': 80, 'smoothing_ms': 45, 'active_rect': rect},
        'summary': {'open': opened, 'pinch': pinched, 'gap': gap, 'required_gap': required,
                    'range_calibrated': calibrated_range},
    }
    return validate_profile(profile)


def validate_profile(profile):
    """Validate a v1 profile and return an independent, JSON-serializable copy."""
    if not isinstance(profile, dict):
        raise ValueError('校准文件必须是一个配置对象')
    if type(profile.get('version')) is not int or profile['version'] != VERSION:
        raise ValueError('不支持的校准文件版本，请重新校准')
    detector = profile.get('detector')
    if not isinstance(detector, str) or not detector.strip() or len(detector) > 80:
        raise ValueError('校准文件缺少有效的检测器名称')
    camera = profile.get('camera')
    if type(camera) is not int or camera < 0:
        raise ValueError('摄像头编号必须是非负整数')
    pointer = profile.get('pointer')
    if not isinstance(pointer, dict):
        raise ValueError('校准文件缺少 pointer 参数')
    close = _number(pointer.get('close_ratio'), '捏合阈值')
    release = _number(pointer.get('release_ratio'), '松开阈值')
    if not 0 < close < release:
        raise ValueError('捏合阈值必须大于零，并且小于松开阈值')
    debounce = _number(pointer.get('debounce_ms'), '稳定时间')
    smoothing = _number(pointer.get('smoothing_ms'), '平滑时间')
    if not 0 <= debounce <= 1000 or not 0 <= smoothing <= 1000:
        raise ValueError('稳定时间和平滑时间必须在 0 到 1000 毫秒之间')
    rect = _rect(pointer.get('active_rect'))
    summary = profile.get('summary')
    if not isinstance(summary, dict):
        raise ValueError('校准文件缺少采样摘要 summary')
    normalized_summary = copy.deepcopy(summary)
    for field, label in (('open', '张开'), ('pinch', '捏合')):
        group = normalized_summary.get(field)
        if not isinstance(group, dict) or type(group.get('count')) is not int or group['count'] < MIN_SAMPLES:
            raise ValueError(f'{label}校准摘要需要至少 {MIN_SAMPLES} 帧有效样本')
        quantiles = [_number(group.get(key), f'{label}{key}') for key in ('p10', 'p50', 'p90')]
        if not 0 <= quantiles[0] <= quantiles[1] <= quantiles[2]:
            raise ValueError(f'{label}校准摘要的分位数顺序不正确')
        group.update(zip(('p10', 'p50', 'p90'), quantiles))
    gap, required = _separation(normalized_summary['open'], normalized_summary['pinch'])
    if not normalized_summary['pinch']['p90'] < close < release < normalized_summary['open']['p10']:
        raise ValueError('捏合与松开阈值必须位于已记录的两组样本之间，请重新校准')
    normalized_summary['gap'] = gap
    normalized_summary['required_gap'] = required
    result = {'version': VERSION, 'detector': detector.strip(), 'camera': camera,
              'pointer': {'close_ratio': close, 'release_ratio': release,
                          'debounce_ms': debounce, 'smoothing_ms': smoothing, 'active_rect': rect},
              'summary': normalized_summary}
    try:
        encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + '\n'
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('校准摘要含有无效数字或不可保存的内容') from exc
    if len(encoded.encode('utf-8')) > MAX_PROFILE_BYTES:
        raise ValueError('校准摘要过大，请重新校准')
    return result


def load_profile(path):
    """Read a small JSON profile; never silently fall back to uncalibrated clicking."""
    target = Path(path)
    try:
        if target.stat().st_size > MAX_PROFILE_BYTES:
            raise ValueError('校准文件过大，请重新校准')
        profile = json.loads(target.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'无法读取校准文件：{exc}') from exc
    return validate_profile(profile)


def save_profile(path, profile):
    """Atomically save validated calibration so interrupted writes keep the last profile."""
    validated = validate_profile(profile)
    target = Path(path)
    temporary = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                         dir=target.parent, prefix=target.name + '.', suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(validated, handle, ensure_ascii=False, allow_nan=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(target)
    except (OSError, UnicodeError) as exc:
        raise ValueError(f'无法保存校准文件：{exc}') from exc
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
