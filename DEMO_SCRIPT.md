# AI Video Editor - Demo Script

**Duration**: ~2:00  
**Setting**: Home (Bedroom → Hall)  
**Cameras**: Main Camera (tripod) + Side Angle/Phone Camera  
**Date**: January 2026

---

## Equipment Needed
- Main camera (tripod-mounted)
- Side angle camera (phone/secondary)
- Props: Banana, Watch, Mug, Laptop

---

## SCRIPT

### Scene 1: Intro (The Jump Cut)
**Camera**: Main Camera (looking at lens)

**Dialogue:**
> "Hi, I'm [NAME]. I built an AI video editor because I hate cutting footage. Watch this..."

**[JUMP CUT - Skip silence]**

**Dialogue:**
> "...did you see that jump? My AI automatically scanned the audio waveform, found the silence, and deleted it."

---

### Scene 2: A-Roll vs B-Roll
**Camera**: Main Camera

**Dialogue:**
> "But it's not just audio. It analyzes visual intent. Right now, it tags this clip as 'A-Roll' because it detects eye contact."

**[CUT TO: Side Angle - Still looking at Main Camera]**

**Dialogue:**
> "...and sees I am talking to the lens."

**[CUT TO: B-Roll - Typing on laptop. Audio continues from Main Camera]**

**Dialogue:**
> "But here, it detects my face is turned away. It labels this as 'B-Roll' and sets it aside."

---

### Scene 3: Multi-Cam Sync
**[CUT TO: Main Camera]**

**Dialogue:**
> "Now watch the synchronization. I'm going to keep talking about the timeline..."

**[CUT TO: Side Angle / Phone Camera]**

**Dialogue:**
> "...and the AI is listening to the phonemes in my speech..."

**[CUT TO: Main Camera]**

**Dialogue:**
> "...matching the audio patterns between these two cameras..."

**[CUT TO: Side Angle / Phone Camera]**

**Dialogue:**
> "...to stitch them together seamlessly."

---

### Scene 4: Object Detection
**[CUT TO: Main Camera]**

**Dialogue:**
> "Now for computer vision. Let's stress test the object detection."

**[CUT TO: Clip holding Banana]**

**Dialogue:**
> "I say 'Banana'..."

**[CUT TO: Clip holding Watch]**

**Dialogue:**
> "...it finds the watch..."

**[CUT TO: Clip holding Mug]**

**Dialogue:**
> "...and it finds the mug."

**[CUT TO: Main Camera]**

**Dialogue:**
> "It matched those specific pixel data to the words in my script instantly."

---

### Scene 5: Action Sequencing (The Walking Montage)
**[CUT TO: Main Camera]**

**Dialogue:**
> "This is the hardest part: Continuity. I filmed random 3-second clips of me walking from my bedroom to the hall, totally out of order. The script simply says 'I walked to the hall.' The AI analyzes the motion vectors to sequence the story automatically. Watch this."

**[THE SEQUENCE PLAYS - NO DIALOGUE]**

**[Cut 1: Low Angle Shot - Your feet walking]**  
**[Cut 2: Mid Shot - Your hand opening the door]**  
**[Cut 3: Back Shot - Camera following you from behind]**  
**[Cut 4: Wide Shot - You entering the Hall and sitting down]**

---

### Scene 6: Outro
**[CUT TO: Main Camera - Now in Hall]**

**Dialogue:**
> "It understood the location change and built that montage instantly. Pretty cool, right?"

**[CUT TO: Screen Recording of the software timeline]**

**Dialogue (Voiceover or continue from Main Camera audio):**
> "This is the future of editing."

**[CUT TO: Main Camera]**

**Dialogue:**
> "See ya!"

---

## Shooting Checklist

### Pre-Production
- [ ] Charge all cameras/phones
- [ ] Test audio levels (built-in or lapel mic)
- [ ] Set up main camera on tripod (eye level)
- [ ] Find side angle position
- [ ] Gather props (banana, watch, mug, laptop)
- [ ] Check lighting (natural window light or ring light)

### Main Filming Session
- [ ] **Scene 1**: Main camera intro + jump cut pause
- [ ] **Scene 2**: Main camera + side angle + B-roll typing
- [ ] **Scene 3**: Multi-cam sync (4 cuts between cameras)
- [ ] **Scene 4**: Main camera + 3 object close-ups (banana, watch, mug)
- [ ] **Scene 5**: Main camera intro + 4 walking shots (OUT OF ORDER)
  - Low angle feet
  - Mid shot hand/door
  - Back shot following
  - Wide shot entering hall
- [ ] **Scene 6**: Main camera in hall + screen recording

### Extra B-Roll (Optional)
- [ ] Typing on laptop (5-10 seconds)
- [ ] Looking at phone
- [ ] Writing notes
- [ ] Any other home activities

### Post-Production Test
1. Save all clips to folder: `E:\Video clipsss\demo_footage\`
2. Save this script as: `E:\Video clipsss\demo_footage\script.txt` (plain text version)
3. Run pipeline:
   ```bash
   python src/main.py --input "E:\Video clipsss\demo_footage" --script "E:\Video clipsss\demo_footage\script.txt" --verbose
   ```
4. Import `.AiEditor/project_timeline.fcpxml` into DaVinci Resolve
5. Verify AI sequencing matches script intent

---

## Features Demonstrated

✅ **Audio Waveform Analysis** (Jump cut detection)  
✅ **A-roll/B-roll Classification** (Eye contact + face orientation)  
✅ **Multi-Camera Sync** (Phoneme matching)  
✅ **Object Detection** (Banana, watch, mug recognition)  
✅ **Action Sequencing** (Motion vector continuity)  
✅ **Location Understanding** (Bedroom → Hall transition)  

---

## Notes

- **Timing**: Speak at normal pace, total runtime should be ~2:00
- **Energy**: Enthusiastic but natural, not overly scripted
- **Jump Cut**: Pause 2-3 seconds between "Watch this..." and "...did you see"
- **Walking Shots**: Film them truly out of order to prove the AI works
- **Screen Recording**: Show the actual timeline in DaVinci Resolve at the end

---

**Ready to film? Let's test this AI!** 🎬
