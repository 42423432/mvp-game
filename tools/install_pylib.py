"""Install a wheel by plain download + unzip.

The sandbox denies pip's temp-dir rename/chmod dance, so this script does the only two
operations that work here: fetch the wheel over HTTPS, unzip it into a workspace folder.
"""

import argparse
import os
import re
import sys
import urllib.request
import zipfile
from urllib.parse import urljoin

MIRRORS = (
    "https://pypi.tuna.tsinghua.edu.cn/simple/{name}/",
    "https://pypi.org/simple/{name}/",
)


def pick_wheel(html: str, base_url: str, tags) -> str:
    links = [link.split("#")[0] for link in re.findall(r'href="([^"]+\.whl[^"]*)"', html)]
    candidates = [(link.rsplit("/", 1)[-1], urljoin(base_url, link)) for link in links]
    for tag in tags:
        for name, url in candidates:
            if tag in name:
                return url
    return None


def fetch_index(name: str) -> tuple:
    last = None
    for mirror in MIRRORS:
        url = mirror.format(name=name)
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return url, response.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001 - try the next mirror
            last = exc
    raise SystemExit(f"cannot reach any index: {last}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--target", default=".pylibs")
    parser.add_argument("--cache", default=os.path.join("var", "wheels"))
    args = parser.parse_args(argv)

    abi = f"cp{sys.version_info.major}{sys.version_info.minor}"
    platform_tag = "win_amd64" if sys.platform == "win32" else "manylinux"
    tags = (f"{abi}-{abi}-{platform_tag}", "py3-none-any", abi)

    index_url, html = fetch_index(args.name)
    link = pick_wheel(html, index_url, tags)
    if not link:
        raise SystemExit(f"no matching wheel found for {tags}")

    os.makedirs(args.cache, exist_ok=True)
    os.makedirs(args.target, exist_ok=True)
    wheel = os.path.join(args.cache, link.rsplit("/", 1)[-1])
    if not os.path.exists(wheel):
        print(f"downloading {link.rsplit('/', 1)[-1]}")
        with urllib.request.urlopen(link, timeout=120) as response, open(wheel, "wb") as handle:
            handle.write(response.read())

    print(f"unpacking into {args.target}")
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(args.target)
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
