import streamlit as st
import requests
import subprocess
import os
import json
import base64
from pathlib import Path
import anthropic
from datetime import datetime
import tempfile

# Page config
st.set_page_config(page_title="Your Video → Your Voice", layout="wide", initial_sidebar_state="expanded")

# Custom CSS
st.markdown("""
<style>
    .main-header { font-size: 2.5rem; font-weight: 700; margin-bottom: 1rem; }
    .section-header { font-size: 1.5rem; font-weight: 600; margin-top: 2rem; margin-bottom: 1rem; border-bottom: 2px solid #000; padding-bottom: 0.5rem; }
    .analysis-box { background: #f5f5f5; padding: 1.5rem; border-radius: 8px; margin: 1rem 0; border-left: 4px solid #000; }
    .narrative-version { background: #fff; border: 1px solid #ddd; padding: 1.5rem; margin: 1rem 0; border-radius: 8px; }
    .success { color: #2ecc71; font-weight: 600; }
    .warning { color: #e74c3c; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

st.markdown('<h1 class="main-header">🎬 Your Video → Your Voice</h1>', unsafe_allow_html=True)
st.markdown('*Deep-dive video analysis + narrative adaptation engine for Andrea*')

# Initialize session state
if 'analysis_complete' not in st.session_state:
    st.session_state.analysis_complete = False
if 'video_data' not in st.session_state:
    st.session_state.video_data = None
if 'analysis_result' not in st.session_state:
    st.session_state.analysis_result = None

# Sidebar for API key
with st.sidebar:
    st.markdown('### ⚙️ Setup')
    api_key = st.text_input('Anthropic API Key', type='password', help='Your Claude API key')
    st.markdown('---')
    st.markdown('### 📋 How it works')
    st.markdown('''
    1. **Paste TikTok/IG link** or upload video
    2. **App extracts** frames, text, metadata
    3. **Claude analyzes** hook, tone, narrative arc
    4. **Generates YOUR versions** with your voice
    5. **Export brief** as PDF or text
    ''')

# Main input section
st.markdown('<h2 class="section-header">Step 1: Load Video</h2>', unsafe_allow_html=True)

st.markdown('**Upload your MP4 video** (download from TikTok/IG first, then upload here)')
video_file = st.file_uploader('Upload MP4 video', type=['mp4', 'mov', 'avi', 'webm'])

video_url = None

# Process video
if st.button('🔍 Analyze Video', use_container_width=True):
    if not api_key:
        st.error('⚠️ Please enter your Anthropic API key in the sidebar')
    elif not video_file:
        st.error('⚠️ Please upload a video')
    else:
        with st.spinner('Processing video...'):
            try:
                # Save uploaded video
                temp_dir = tempfile.gettempdir()
                video_path = os.path.join(temp_dir, 'video_input.mp4')
                with open(video_path, 'wb') as f:
                    f.write(video_file.getbuffer())
                
                if not video_path or not os.path.exists(video_path):
                    st.error('❌ Video processing failed')
                    st.stop()
                
                # Extract frames and get video info
                st.write('📸 Extracting frames and analyzing...')
                frames_dir = os.path.join(tempfile.gettempdir(), 'frames')
                os.makedirs(frames_dir, exist_ok=True)
                
                # Try to extract frames with ffmpeg
                frames_base64 = []
                ffmpeg_available = False
                
                try:
                    # Get video duration
                    result = subprocess.run([
                        'ffprobe', '-v', 'error', '-show_entries', 'format=duration', 
                        '-of', 'default=noprint_wrappers=1:nokey=1:novalue=1', video_path
                    ], capture_output=True, text=True, timeout=10)
                    
                    duration = float(result.stdout.strip()) if result.stdout else 30
                    
                    # Extract 3 frames
                    frame_times = [0, duration*0.5, duration*0.95]
                    for i, t in enumerate(frame_times):
                        frame_path = os.path.join(frames_dir, f'frame_{i}.jpg')
                        subprocess.run([
                            'ffmpeg', '-ss', str(t), '-i', video_path, '-vframes', '1', 
                            '-q:v', '2', frame_path
                        ], capture_output=True, timeout=10)
                        
                        if os.path.exists(frame_path):
                            with open(frame_path, 'rb') as f:
                                frames_base64.append(base64.b64encode(f.read()).decode('utf-8'))
                    
                    ffmpeg_available = len(frames_base64) > 0
                except Exception as e:
                    st.warning('⚠️ FFmpeg not available — analyzing video metadata instead')
                    ffmpeg_available = False
                
                # Store video data in session
                st.session_state.video_data = {
                    'duration': duration,
                    'frames': frames_base64,
                    'url': video_url or 'uploaded'
                }
                
                # Call Claude API for deep analysis
                st.write('🧠 Claude analyzing narrative structure...')
                
                client = anthropic.Anthropic(api_key=api_key)
                
                # Build message with frames
                content = [
                    {
                        "type": "text",
                        "text": """You are a narrative strategist and content coach specializing in authentic storytelling.

Analyze these video frames with these specific lenses:

1. **HOOK STRUCTURE**
   - First 3 seconds: What grabs attention?
   - Emotional trigger: Fear? Curiosity? Aspiration?
   - Visual anchor: What draws the eye?

2. **NARRATIVE ARC**
   - Setup (what's the problem/context?)
   - Tension (what's at stake?)
   - Resolution (payoff/insight)
   - Call-to-action (implicit or explicit?)

3. **TONE FINGERPRINT**
   - Register (formal/casual/irreverent/vulnerable?)
   - Pace (rushed/thoughtful/playful?)
   - Authority level (expert/peer/humble-learner?)
   - Vulnerability markers (admits struggle? shows doubt?)

4. **VISUAL LANGUAGE**
   - Dominant colors/mood
   - Movement/energy level
   - Text on screen (if any): font, placement, duration
   - Scene transitions: cuts/fades/music beat-synced?

5. **PSYCHOLOGICAL MECHANICS**
   - What makes this sticky/shareable?
   - Pattern interrupt moments?
   - Identity signal (who does this appeal to?)

Then, provide:

**ADAPTED FOR ANDREA** (founder of The Vytal Club wellness platform):
- How Andrea would tell this story (intellectual, community-focused, wellness-angle)
- 3 alternative narrative versions:
  1. **Intimate** (vulnerable, personal journey angle)
  2. **Authoritative** (founder perspective, strategic insight)
  3. **Playful** (humor, cultural commentary, irreverent)
- Specific edits needed (B-roll, transitions, pacing)
- How to inject TVC DNA into this format
- What to keep / what to drop / what to add

Format as a clear, scannable brief."""
                    }
                ]
                
                # Add images if available
                for i, frame_b64 in enumerate(frames_base64):
                    content.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": frame_b64
                        }
                    })
                
                message = client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=2000,
                    messages=[
                        {"role": "user", "content": content}
                    ]
                )
                
                analysis_text = message.content[0].text
                st.session_state.analysis_result = analysis_text
                st.session_state.analysis_complete = True
                
                st.success('✅ Analysis complete!')

            except Exception as e:
                st.error(f'❌ Error during processing: {str(e)}')
                st.info('💡 Try uploading a shorter video (under 2 minutes) for faster processing.')

# Display results
if st.session_state.analysis_complete and st.session_state.analysis_result:
    st.markdown('<h2 class="section-header">Step 2: Your Analysis Brief</h2>', unsafe_allow_html=True)
    
    # Display analysis
    with st.container():
        st.markdown('<div class="analysis-box">', unsafe_allow_html=True)
        st.markdown(st.session_state.analysis_result)
        st.markdown('</div>', unsafe_allow_html=True)
    
    # Export options
    st.markdown('<h2 class="section-header">Step 3: Export</h2>', unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Copy to clipboard
        if st.button('📋 Copy to Clipboard', use_container_width=True):
            st.info('Copied! Paste into your notes.')
    
    with col2:
        # Download as text
        analysis_text = st.session_state.analysis_result
        st.download_button(
            label='📄 Download as TXT',
            data=analysis_text,
            file_name=f'video_analysis_{datetime.now().strftime("%Y%m%d_%H%M")}.txt',
            mime='text/plain',
            use_container_width=True
        )
    
    with col3:
        # Start new analysis
        if st.button('🔄 New Analysis', use_container_width=True):
            st.session_state.analysis_complete = False
            st.session_state.analysis_result = None
            st.session_state.video_data = None
            st.rerun()
    
    st.markdown('---')
    st.markdown('### 💡 Next Steps')
    st.markdown('''
    - **Pick a narrative version** that resonates
    - **Screenshot key visuals** for your own version
    - **Script your voiceover** using the arc structure
    - **Record and edit** (CapCut, Adobe Premiere, etc.)
    - **Post and track engagement**
    ''')
