import json, subprocess, pathlib, array, math
from fractions import Fraction
for fps in (30,60):
    path=pathlib.Path(f"build/evidence/smoke{fps}.mp4")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(path)]))
    v=next(s for s in info["streams"] if s["codec_type"]=="video")
    a=next(s for s in info["streams"] if s["codec_type"]=="audio")
    assert (v["codec_name"],v["width"],v["height"],int(v["nb_read_frames"]))==("h264",1080,1920,fps*2),v
    assert abs(float(Fraction(v["avg_frame_rate"]))-fps)<.1,v
    assert abs(float(v["duration"])-2)<.05,v
    assert a["codec_name"]=="aac" and int(a["sample_rate"])==48000 and abs(float(a["duration"])-2)<.025,a
    pcm=array.array("h",subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vn","-f","s16le","-ac","1","-"]))
    assert max(map(abs,pcm))>100,"No actual impact sound"
    assert 0.001<math.sqrt(sum(x*x for x in pcm)/len(pcm))/32768<.8,"Bad audio levels"
    # Independent deterministic fixture timings, derived from 240Hz collision ticks.
    expected=[75/240,160/240,246/240,333/240,421/240]
    starts=[]; last=-10000
    for i,x in enumerate(pcm):
        if abs(x)>500:
            if i-last>2400: starts.append(i/48000)
            last=i
    assert len(starts)==len(expected) and all(abs(x-y)<0.020 for x,y in zip(starts,expected)), (fps,starts,expected)
    print("AUDIO_SYNC_OK",fps,starts,"max error",max(abs(x-y) for x,y in zip(starts,expected)))
    pathlib.Path(f"build/evidence/ffprobe{fps}.json").write_text(json.dumps(info,indent=2))
    print(f"VIDEO_OK {fps} fps / {v['nb_read_frames']} frames / {v['duration']} sec / AAC {a['duration']} sec / peak {max(map(abs,pcm))}")
path=pathlib.Path("build/evidence/mixed30.mp4")
info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(path)]))
v=next(s for s in info["streams"] if s["codec_type"]=="video")
a=next(s for s in info["streams"] if s["codec_type"]=="audio")
assert (v["codec_name"],v["width"],v["height"],int(v["nb_read_frames"]))==("h264",1080,1920,60)
assert abs(float(v["duration"])-2)<.05 and a["codec_name"]=="aac" and abs(float(a["duration"])-2)<.025
pcm=array.array("h",subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vn","-f","s16le","-ac","1","-"]))
assert max(map(abs,pcm))>100,"Mixed scene has no impact audio"
pathlib.Path("build/evidence/mixed-ffprobe.json").write_text(json.dumps(info,indent=2))
print("MIXED_VIDEO_OK",v["nb_read_frames"],v["duration"],a["duration"],"audio peak",max(map(abs,pcm)))


path=pathlib.Path("build/evidence/expanded60.mp4")
info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(path)]))
v=next(s for s in info["streams"] if s["codec_type"]=="video")
a=next(s for s in info["streams"] if s["codec_type"]=="audio")
assert (v["codec_name"],v["width"],v["height"],int(v["nb_read_frames"]))==("h264",1080,1920,120)
assert abs(float(v["duration"])-2)<.05 and a["codec_name"]=="aac" and abs(float(a["duration"])-2)<.025
pcm=array.array("h",subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vn","-f","s16le","-ac","1","-"]))
assert max(map(abs,pcm))>100,"Advanced scene has no impact audio"
pathlib.Path("build/evidence/expanded-ffprobe.json").write_text(json.dumps(info,indent=2))
print("ADVANCED_VIDEO_OK",v["nb_read_frames"],v["duration"],a["duration"],"audio peak",max(map(abs,pcm)))


path=pathlib.Path("build/evidence/imported60.mp4")
info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(path)]))
v=next(s for s in info["streams"] if s["codec_type"]=="video")
a=next(s for s in info["streams"] if s["codec_type"]=="audio")
assert (v["codec_name"],v["width"],v["height"],int(v["nb_read_frames"]))==("h264",1080,1920,120)
assert abs(float(v["duration"])-2)<.05 and a["codec_name"]=="aac" and abs(float(a["duration"])-2)<.025
pcm=array.array("h",subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vn","-f","s16le","-ac","1","-"]))
assert max(map(abs,pcm))>100,"Imported scene has no impact audio"
pathlib.Path("build/evidence/imported-ffprobe.json").write_text(json.dumps(info,indent=2))
print("IMPORTED_TEMPLATE_VIDEO_OK",v["nb_read_frames"],v["duration"],a["duration"],"audio peak",max(map(abs,pcm)))

# Independent checks for all ten files from one actual service queue.
for i in range(1,11):
    path=pathlib.Path(f"build/evidence/batch{i:02d}.mp4")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(path)]))
    v=next(s for s in info["streams"] if s["codec_type"]=="video")
    a=next(s for s in info["streams"] if s["codec_type"]=="audio")
    fps=30 if i%2 else 60
    assert (v["codec_name"],v["width"],v["height"],int(v["nb_read_frames"]))==("h264",1080,1920,fps)
    assert abs(float(Fraction(v["avg_frame_rate"]))-fps)<.1 and abs(float(v["duration"])-1)<.05
    assert a["codec_name"]=="aac" and int(a["sample_rate"])==48000 and abs(float(a["duration"])-1)<.025
    pcm=array.array("h",subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vn","-f","s16le","-ac","1","-"]))
    assert max(map(abs,pcm))>100, f"Batch {i}: no impact audio"
    pathlib.Path(f"build/evidence/batch{i:02d}-ffprobe.json").write_text(json.dumps(info,indent=2))
    print("BATCH_VIDEO_OK",i,fps,v["nb_read_frames"],v["duration"],a["duration"],"peak",max(map(abs,pcm)))

# The actual Generation Studio queue produced two 12s scenes selected from the mixed collection.
for i in range(1,3):
    path=pathlib.Path(f"build/evidence/generated{i}.mp4")
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_streams","-show_format","-of","json",str(path)]))
    v=next(s for s in info["streams"] if s["codec_type"]=="video")
    a=next(s for s in info["streams"] if s["codec_type"]=="audio")
    assert (v["codec_name"],v["width"],v["height"],int(v["nb_read_frames"]))==("h264",1080,1920,360)
    assert abs(float(Fraction(v["avg_frame_rate"]))-30)<.1 and abs(float(v["duration"])-12)<.05
    assert a["codec_name"]=="aac" and int(a["sample_rate"])==48000 and abs(float(a["duration"])-12)<.025
    pcm=array.array("h",subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-vn","-f","s16le","-ac","1","-"]))
    assert max(map(abs,pcm))>100,f"Generated {i}: no impact audio"
    pathlib.Path(f"build/evidence/generated{i}-ffprobe.json").write_text(json.dumps(info,indent=2))
    print("GENERATED_VIDEO_OK",i,v["nb_read_frames"],v["duration"],a["duration"],"peak",max(map(abs,pcm)))
