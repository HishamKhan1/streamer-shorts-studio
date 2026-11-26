@echo off
cd /d "%~dp0"
if not exist ".shorts_venv\Scripts\python.exe" (
 echo Install Auto Detection first.
 pause
 exit /b 1
)
".shorts_venv\Scripts\python.exe" -m pip install "mediapipe>=0.10.21,<0.11"
if errorlevel 1 goto fail
".shorts_venv\Scripts\python.exe" -c "import cv2, mediapipe as mp; assert hasattr(mp,'tasks'); print('MediaPipe and OpenCV loaded')"
if errorlevel 1 goto fail
if not exist models mkdir models
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $u='https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter_landscape/float16/latest/selfie_segmenter_landscape.tflite'; Invoke-WebRequest -UseBasicParsing -Uri $u -OutFile 'models\selfie_segmenter_landscape.tmp'; Move-Item -Force 'models\selfie_segmenter_landscape.tmp' 'models\selfie_segmenter_landscape.tflite'"
if errorlevel 1 goto fail
".shorts_venv\Scripts\python.exe" -c "import mediapipe as mp; o=mp.tasks.vision.ImageSegmenterOptions(base_options=mp.tasks.BaseOptions(model_asset_path='models/selfie_segmenter_landscape.tflite')); m=mp.tasks.vision.ImageSegmenter.create_from_options(o); m.close(); print('Model loads successfully')"
if errorlevel 1 goto fail
echo Person AI installed. Restart Streamer Shorts Studio.
pause
exit /b 0
:fail
echo Person AI setup failed. Regular and green key modes remain available if OpenCV works.
pause
exit /b 1
