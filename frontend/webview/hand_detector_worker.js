/* Classic worker: Emscripten loads its Wasm glue with importScripts. No camera frames leave it. */
let detector = null;
self.onmessage = async ({ data }) => {
  try {
    if (data.type === 'init') {
      importScripts(data.base + '/vision_bundle.js');
      const files = await Vision.FilesetResolver.forVisionTasks(data.base + '/wasm');
      detector = await Vision.HandLandmarker.createFromOptions(files, {
        canvas: new OffscreenCanvas(640, 480),
        baseOptions: { modelAssetPath:data.base + '/hand_landmarker.task', delegate:'CPU' },
        runningMode:'VIDEO', numHands:2,
        minHandDetectionConfidence:.5, minHandPresenceConfidence:.5, minTrackingConfidence:.5,
      });
      self.postMessage({ type:'ready' });
    } else if (data.type === 'frame') {
      try {
        const started = performance.now();
        const result = detector.detectForVideo(data.image, data.timestamp);
        self.postMessage({ type:'result', landmarks:result.landmarks, worldLandmarks:result.worldLandmarks, handedness:result.handedness,
          inferenceMs:performance.now()-started });
      } finally { data.image.close(); }
    }
  } catch (error) {
    self.postMessage({ type:'error', message:String(error.message || error) });
  }
};
