import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings

RUNNER = """import cv2,json,sys
path=sys.argv[1]
cap=cv2.VideoCapture(path)
cascade=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
frames=0; black=0; flicker=0; face_missing=0; previous=None
while True:
 ok,frame=cap.read()
 if not ok: break
 frames+=1
 if frames%30: continue
 gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
 mean=float(gray.mean())
 if mean<15: black+=1
 if previous is not None and abs(mean-previous)>20: flicker+=1
 previous=mean
 faces=cascade.detectMultiScale(gray,1.1,4)
 if len(faces)==0: face_missing+=1
cap.release()
checked=max(1,frames//30)
score=max(0,round(100-(black/checked*50)-(flicker/checked*30)-(face_missing/checked*20),1))
print(json.dumps({"frames":frames,"checked_frames":checked,"black_frame_pct":round(black/checked*100,1),"flicker_pct":round(flicker/checked*100,1),"face_missing_pct":round(face_missing/checked*100,1),"quality_score":score,"status":"pass" if score>=75 else "review"}))
"""


def analyze_quality(video_path: Path) -> dict:
    settings = get_settings()
    python_exe = settings.quality_python_exe or sys.executable
    result = subprocess.run(
        [python_exe, "-c", RUNNER, str(video_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    import json
    return json.loads(result.stdout.strip())
