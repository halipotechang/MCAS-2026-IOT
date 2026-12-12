#!/usr/bin/env bash
# 下載 MediaPipe FaceLandmarker 模型（約 3.7 MB）
set -e
cd "$(dirname "$0")/.."
mkdir -p models
curl -L -o models/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
ls -lh models/face_landmarker.task
