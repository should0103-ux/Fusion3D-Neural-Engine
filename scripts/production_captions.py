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

def verify_decoded_captions(decoded,cues):
    """Verify complete decoded SRT cue sequence, including millisecond timing."""
    import re
    def parse_stamp(value):
        h,m,s,ms=map(int,re.split(r"[:,]",value))
        if m>=60 or s>=60:raise RuntimeError("Invalid decoded subtitle timestamp")
        return ((h*60+m)*60+s)*1000+ms
    blocks=re.split(r"\n[ \t]*\n",decoded.replace("\r\n","\n").strip()) if decoded.strip() else []
    if len(blocks)!=len(cues):raise RuntimeError("Decoded subtitle cue count mismatch")
    for i,(block,cue) in enumerate(zip(blocks,cues),1):
        lines=block.splitlines()
        if len(lines)<3 or lines[0].strip()!=str(i):raise RuntimeError("Invalid decoded subtitle sequence")
        match=re.fullmatch(r"(\d{2,}:\d{2}:\d{2},\d{3}) --> (\d{2,}:\d{2}:\d{2},\d{3})",lines[1].strip())
        if not match:raise RuntimeError("Invalid decoded subtitle interval")
        start,end=map(parse_stamp,match.groups())
        if abs(start-cue["start_ms"])>1 or abs(end-cue["end_ms"])>1:
            raise RuntimeError("Decoded subtitle timing mismatch")
        if "\n".join(lines[2:])!=cue["text"]:raise RuntimeError("Decoded subtitle text mismatch")
