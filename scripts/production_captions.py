"""Editable shot-timed captions; no speech recognition or word-alignment claims."""
from pathlib import Path
import unicodedata

def milliseconds(frame,fps):
    return (1000*frame+fps//2)//fps

def stamp(ms):
    sec,ms=divmod(ms,1000)
    minute,sec=divmod(sec,60)
    hour,minute=divmod(minute,60)
    return f"{hour:02d}:{minute:02d}:{sec:02d},{ms:03d}"

def caption_text(shot):
    text=shot.get("caption",shot.get("narration",""))
    if not isinstance(text,str) or len(text)>1000:
        raise ValueError("Caption must be a string of at most 1000 characters")
    if any(unicodedata.category(c)=="Cc" and c not in "\n\r\t" for c in text):
        raise ValueError("Invalid caption control character")
    # Keep one literal line per cue; no embedded SRT or markup syntax.
    text=" ".join(text.split())
    if any(c in text for c in ("<",">","{","}","-->")):
        raise ValueError("Caption must be plain text without subtitle markup")
    return text

def write_captions(shots,records,fps,path):
    if len(shots)!=len(records):raise ValueError("Shot count mismatch")
    cues=[]
    for shot,r in zip(shots,records):
        text=caption_text(shot)
        if not text:continue
        start=milliseconds(r["first_frame"],fps)
        end=milliseconds(r["first_frame"]+r["frames"],fps)
        if end<=start:raise ValueError("Invalid caption interval")
        cues.append({"start_ms":start,"end_ms":end,"text":text})
    if cues:
        lines=[]
        for i,c in enumerate(cues,1):
            lines.append(f'{i}\n{stamp(c["start_ms"])} --> {stamp(c["end_ms"])}\n{c["text"]}\n')
        Path(path).write_text("\n".join(lines),encoding="utf-8")
    return cues
