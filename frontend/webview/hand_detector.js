// Worker inference keeps camera processing out of the card animation loop.
export async function createHandDetector() {
  const base = new URL('/assets/hand', window.location.href).href;
  if (typeof Worker === 'function' && typeof OffscreenCanvas === 'function' && typeof createImageBitmap === 'function') {
    const worker = new Worker(new URL('./hand_detector_worker.js', import.meta.url));
    let pending = null, timer = 0, closed = false;
    const rejectPending = error => {
      window.clearTimeout(timer);
      pending?.reject(error);
      pending = null;
    };
    worker.onmessage = ({ data }) => {
      window.clearTimeout(timer);
      const current = pending;
      pending = null;
      if (data.type === 'error') current?.reject(new Error(data.message));
      else current?.resolve(data);
    };
    worker.onerror = event => rejectPending(new Error(event.message || '手部识别启动失败'));
    const request = (message, transfers = [], timeout = 5000) => new Promise((resolve, reject) => {
      if (closed) { reject(new Error('识别已停止')); return; }
      if (pending) { reject(new Error('上一帧仍在处理中')); return; }
      pending = { resolve, reject };
      timer = window.setTimeout(() => rejectPending(new Error('手部识别超时，请重新开启手势模式')), timeout);
      worker.postMessage(message, transfers);
    });
    try {
      await request({ type:'init', base }, [], 30000);
      return {
        async detect(video, timestamp) {
          const image = await createImageBitmap(video);
          if (closed) { image.close(); throw new Error('识别已停止'); }
          return request({ type:'frame', image, timestamp }, [image]);
        },
        close() { closed = true; rejectPending(new Error('识别已停止')); worker.terminate(); },
      };
    } catch (_) {
      closed = true;
      rejectPending(new Error('工作线程不可用'));
      worker.terminate();
    }
  }
  // Older browsers can still use the same local model, at a bounded camera rate.
  const { FilesetResolver, HandLandmarker } = await import('/assets/hand/vision_bundle.module.js');
  const files = await FilesetResolver.forVisionTasks(base + '/wasm');
  const detector = await HandLandmarker.createFromOptions(files, {
    baseOptions:{ modelAssetPath:base + '/hand_landmarker.task', delegate:'CPU' },
    runningMode:'VIDEO', numHands:2,
    minHandDetectionConfidence:.5, minHandPresenceConfidence:.5, minTrackingConfidence:.5,
  });
  return {
    async detect(video, timestamp) {
      const started = performance.now();
      const result = detector.detectForVideo(video, timestamp);
      return { ...result, inferenceMs:performance.now()-started };
    },
    close() { detector.close(); },
  };
}
