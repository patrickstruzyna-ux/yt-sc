import os
import logging
import tempfile
import shutil
import json
from flask import Flask, render_template, request, jsonify, send_file, session, url_for, redirect
from werkzeug.utils import secure_filename
import uuid

# Import our utility modules
from youtube_utils import extract_transcript, download_youtube_video, is_valid_youtube_url
from video_processor import create_segmentation_script, process_video_segments

# Configure logging
logging.basicConfig(level=logging.DEBUG)

# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "youtube-segmenter-secret")

# Create a directory for temporary files
TEMP_DIR = os.path.join(tempfile.gettempdir(), 'youtube_segmenter')
os.makedirs(TEMP_DIR, exist_ok=True)

# Create a directory for output files
OUTPUT_DIR = os.path.join('static', 'output')
os.makedirs(OUTPUT_DIR, exist_ok=True)

@app.route('/')
def index():
    """Render the main page."""
    return render_template('index.html')

@app.route('/process', methods=['POST'])
def process():
    """Process a YouTube URL to extract transcript and segment video."""
    try:
        # Get YouTube URL from request
        youtube_url = request.form.get('youtube_url')
        
        if not youtube_url:
            return jsonify({'status': 'error', 'message': 'No YouTube URL provided'}), 400
        
        # Validate YouTube URL
        if not is_valid_youtube_url(youtube_url):
            return jsonify({'status': 'error', 'message': 'Invalid YouTube URL'}), 400
        
        # Generate a unique session ID for this processing job
        session_id = str(uuid.uuid4())
        session['session_id'] = session_id
        
        # Create session directory
        session_dir = os.path.join(TEMP_DIR, session_id)
        output_dir = os.path.join(OUTPUT_DIR, session_id)
        os.makedirs(session_dir, exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)
        
        # Extract transcript
        transcript = extract_transcript(youtube_url)
        if not transcript:
            return jsonify({'status': 'error', 'message': 'Could not extract transcript from this video'}), 400
        
        # Save transcript for reference
        transcript_path = os.path.join(session_dir, 'transcript.json')
        with open(transcript_path, 'w') as f:
            json.dump(transcript, f)
        
        # Create segmentation script (we can do this with just the transcript)
        script_path = create_segmentation_script(transcript, session_dir)
        
        # Try to download YouTube video
        video_path = download_youtube_video(youtube_url, session_dir)
        
        if video_path:
            # If video download was successful, process video segments
            segments_info = process_video_segments(video_path, script_path, output_dir)
            
            # Save minimal segments info to session, um die Cookie-Größe zu reduzieren
            # Wir speichern nur die wichtigsten Informationen, nicht das komplette segments_info
            session['has_segments'] = True
            session['output_dir'] = output_dir
            session['video_downloaded'] = True
            
            # Speichere die vollständigen Segmentinformationen in einer temporären Datei
            segments_file = os.path.join(session_dir, 'segments_info.json')
            with open(segments_file, 'w') as f:
                json.dump(segments_info, f)
            
            return jsonify({
                'status': 'success', 
                'message': 'Video processed successfully',
                'session_id': session_id,
                'segments_info': segments_info
            })
        else:
            # If video download failed, we can still provide the transcript and segmentation script
            if script_path and os.path.exists(script_path):
                with open(script_path, 'r') as f:
                    segments_info = json.load(f)
            else:
                # Fallback if script_path is not valid
                logging.error("Script path is not valid or file doesn't exist")
                return jsonify({'status': 'error', 'message': 'Failed to load segmentation script'}), 500
            
            # Save minimal information in session to avoid cookie size issues
            session['has_segments'] = True
            session['output_dir'] = output_dir
            session['video_downloaded'] = False
            session['youtube_url'] = youtube_url
            session['script_path'] = script_path
            
            # Speichere die vollständigen Segmentinformationen in einer temporären Datei
            segments_file = os.path.join(session_dir, 'segments_info.json')
            with open(segments_file, 'w') as f:
                json.dump(segments_info, f)
            # Wir können nicht das gesamte Transcript speichern, da es zu groß sein könnte
            # und zu Cookie-Größenproblemen führen könnte
            
            return jsonify({
                'status': 'download_failed', 
                'message': 'Transkript wurde erfolgreich extrahiert, aber der Video-Download ist fehlgeschlagen. Du kannst dein eigenes Video hochladen.',
                'session_id': session_id,
                'segments_info': segments_info
            })
        
    except Exception as e:
        logging.exception("Error processing YouTube URL")
        return jsonify({'status': 'error', 'message': f'An error occurred: {str(e)}'}), 500

@app.route('/segments/<session_id>')
def get_segments(session_id):
    """Get information about segments for a specific session."""
    try:
        if (not session.get('has_segments') and 'segments_info' not in session) or session.get('session_id') != session_id:
            return jsonify({'status': 'error', 'message': 'Session not found or expired'}), 404
        
        # Wenn segments_info direkt in der Session ist (alte Methode), verwenden wir das
        if 'segments_info' in session:
            segments_info = session['segments_info']
        # Ansonsten laden wir die Segmente aus der temporären Datei
        else:
            session_dir = os.path.join(TEMP_DIR, session_id)
            segments_file = os.path.join(session_dir, 'segments_info.json')
            
            if os.path.exists(segments_file):
                with open(segments_file, 'r') as f:
                    segments_info = json.load(f)
            else:
                # Wenn wir die Datei nicht finden können, versuchen wir es mit dem Skriptpfad
                script_path = session.get('script_path')
                if script_path and os.path.exists(script_path):
                    with open(script_path, 'r') as f:
                        segments_info = json.load(f)
                else:
                    return jsonify({'status': 'error', 'message': 'Segment information not found'}), 404
            
        return jsonify({
            'status': 'success',
            'segments_info': segments_info
        })
    
    except Exception as e:
        logging.exception("Error retrieving segments")
        return jsonify({'status': 'error', 'message': f'An error occurred: {str(e)}'}), 500

@app.route('/download/<session_id>/<filename>')
def download_segment(session_id, filename):
    """Download a specific video segment."""
    try:
        if session.get('session_id') != session_id:
            return jsonify({'status': 'error', 'message': 'Session not found or expired'}), 404
            
        output_dir = session.get('output_dir')
        if not output_dir:
            return jsonify({'status': 'error', 'message': 'Output directory not found'}), 404
            
        file_path = os.path.join(output_dir, secure_filename(filename))
        
        if not os.path.exists(file_path):
            return jsonify({'status': 'error', 'message': 'File not found'}), 404
            
        return send_file(file_path, as_attachment=True)
    
    except Exception as e:
        logging.exception("Error downloading segment")
        return jsonify({'status': 'error', 'message': f'An error occurred: {str(e)}'}), 500

@app.route('/cleanup', methods=['POST'])
def cleanup():
    """Clean up temporary files for a session."""
    try:
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'status': 'error', 'message': 'No active session'}), 400
        
        # Clean up temporary directory
        session_dir = os.path.join(TEMP_DIR, session_id)
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
        
        # Clean up output directory if specified
        if request.form.get('cleanup_output') == 'true':
            output_dir = os.path.join(OUTPUT_DIR, session_id)
            if os.path.exists(output_dir):
                shutil.rmtree(output_dir)
        
        # Clear session
        session.pop('session_id', None)
        session.pop('segments_info', None)
        session.pop('has_segments', None)
        session.pop('output_dir', None)
        session.pop('youtube_url', None)
        session.pop('script_path', None)
        session.pop('transcript', None)
        session.pop('video_downloaded', None)
        
        return jsonify({'status': 'success', 'message': 'Cleanup completed'})
    
    except Exception as e:
        logging.exception("Error during cleanup")
        return jsonify({'status': 'error', 'message': f'An error occurred: {str(e)}'}), 500

@app.route('/upload_video', methods=['POST'])
def upload_video():
    """Upload a video file for processing with an existing transcript."""
    try:
        if 'video_file' not in request.files:
            return jsonify({'status': 'error', 'message': 'Keine Videodatei hochgeladen'}), 400
            
        video_file = request.files['video_file']
        if video_file.filename == '':
            return jsonify({'status': 'error', 'message': 'Keine Videodatei ausgewählt'}), 400
            
        # Check if we have an active session with transcript
        session_id = session.get('session_id')
        if not session_id:
            return jsonify({'status': 'error', 'message': 'Keine aktive Sitzung. Bitte verarbeite zuerst eine YouTube-URL.'}), 400
            
        script_path = session.get('script_path')
        if not script_path:
            return jsonify({'status': 'error', 'message': 'Kein Segmentierungsskript gefunden. Bitte verarbeite zuerst eine YouTube-URL.'}), 400
            
        # Wenn das Script nicht mehr existiert, aber noch in der Session ist, prüfen wir, ob wir es aus dem Segments-Info rekonstruieren können
        if not os.path.exists(script_path):
            # Erstelle das Session-Verzeichnis, falls es nicht existiert
            session_dir = os.path.join(TEMP_DIR, session_id)
            os.makedirs(session_dir, exist_ok=True)
            
            # Versuche, das Script aus den vorhandenen Segments-Info zu rekonstruieren
            if 'segments_info' in session:
                script_path = os.path.join(session_dir, 'transcript.json')
                with open(script_path, 'w') as f:
                    json.dump(session['segments_info'], f)
                session['script_path'] = script_path
            else:
                return jsonify({'status': 'error', 'message': 'Segmentierungsinformationen verloren. Bitte verarbeite erneut eine YouTube-URL.'}), 400
            
        # Get the session directories
        session_dir = os.path.join(TEMP_DIR, session_id)
        output_dir = os.path.join(OUTPUT_DIR, session_id)
        
        # Save the uploaded file
        filename = secure_filename(video_file.filename)
        video_path = os.path.join(session_dir, filename)
        video_file.save(video_path)
        
        # Process the uploaded video with the existing segmentation script
        segments_info = process_video_segments(video_path, script_path, output_dir)
        
        # Save minimal segments info to session, um die Cookie-Größe zu reduzieren
        session['has_segments'] = True
        session['output_dir'] = output_dir
        session['video_downloaded'] = True
        
        # Speichere die vollständigen Segmentinformationen in einer temporären Datei
        segments_file = os.path.join(session_dir, 'segments_info.json')
        with open(segments_file, 'w') as f:
            json.dump(segments_info, f)
        
        return jsonify({
            'status': 'success', 
            'message': 'Video hochgeladen und erfolgreich verarbeitet',
            'session_id': session_id,
            'segments_info': segments_info
        })
        
    except Exception as e:
        logging.exception("Fehler beim Verarbeiten des hochgeladenen Videos")
        return jsonify({'status': 'error', 'message': f'Ein Fehler ist aufgetreten: {str(e)}'}), 500

@app.errorhandler(404)
def page_not_found(e):
    """Handle 404 errors."""
    return render_template('index.html', error="Page not found"), 404

@app.route('/direct_upload', methods=['POST'])
def direct_upload():
    """Upload a video file directly for processing."""
    try:
        if 'video_file' not in request.files:
            return jsonify({'status': 'error', 'message': 'Keine Videodatei hochgeladen'}), 400
            
        video_file = request.files['video_file']
        if video_file.filename == '':
            return jsonify({'status': 'error', 'message': 'Keine Videodatei ausgewählt'}), 400
            
        # Generate a unique session ID for this processing job
        session_id = str(uuid.uuid4())
        session['session_id'] = session_id
        
        # Create directories for this session
        session_dir = os.path.join(TEMP_DIR, session_id)
        os.makedirs(session_dir, exist_ok=True)
        
        output_dir = os.path.join(OUTPUT_DIR, session_id)
        os.makedirs(output_dir, exist_ok=True)
        
        # Save the uploaded video file
        video_filename = secure_filename(video_file.filename)
        video_path = os.path.join(session_dir, video_filename)
        video_file.save(video_path)
        
        transcript = None
        
        # Check if a transcript file was uploaded
        if 'transcript_file' in request.files and request.files['transcript_file'].filename != '':
            transcript_file = request.files['transcript_file']
            transcript_filename = secure_filename(transcript_file.filename)
            transcript_path = os.path.join(session_dir, transcript_filename)
            transcript_file.save(transcript_path)
            
            # Process the transcript file based on its extension
            ext = os.path.splitext(transcript_filename)[1].lower()
            if ext == '.json':
                # Assuming JSON file has format similar to what extract_transcript would return
                with open(transcript_path, 'r') as f:
                    transcript = json.load(f)
            elif ext in ['.srt', '.vtt', '.txt']:
                # Basic parsing of subtitle files - this would need more robust implementation
                # For now, just read the lines and create a simple transcript
                transcript = []
                with open(transcript_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    text = ' '.join([line.strip() for line in lines if line.strip()])
                    # Create a simple timestamp-based segmentation, this is just a fallback
                    transcript.append({
                        'text': text,
                        'start': 0,
                        'duration': 60  # Default to 60 seconds per segment
                    })
        
        # If no transcript file was provided, try to generate one from the video
        if not transcript:
            # Here we would need speech recognition, but it's complex for a Flask app
            # For now, create a basic template with the video filename
            transcript = [{
                'text': f"Segment from {os.path.splitext(video_filename)[0]}",
                'start': 0,
                'duration': 60  # Default to 60 seconds
            }]
        
        # Save transcript
        transcript_json_path = os.path.join(session_dir, 'transcript.json')
        with open(transcript_json_path, 'w') as f:
            json.dump(transcript, f)
        
        # Create segmentation script
        script_path = create_segmentation_script(transcript, session_dir)
        
        # Process video segments
        segments_info = process_video_segments(video_path, script_path, output_dir)
        
        # Save minimal segments info to session, um die Cookie-Größe zu reduzieren
        session['has_segments'] = True
        session['output_dir'] = output_dir
        session['video_downloaded'] = True
        
        # Speichere die vollständigen Segmentinformationen in einer temporären Datei
        segments_file = os.path.join(session_dir, 'segments_info.json')
        with open(segments_file, 'w') as f:
            json.dump(segments_info, f)
        
        return jsonify({
            'status': 'success', 
            'message': 'Video hochgeladen und erfolgreich verarbeitet',
            'session_id': session_id,
            'segments_info': segments_info
        })
        
    except Exception as e:
        logging.exception("Fehler beim Verarbeiten des hochgeladenen Videos")
        return jsonify({'status': 'error', 'message': f'Ein Fehler ist aufgetreten: {str(e)}'}), 500

@app.errorhandler(500)
def server_error(e):
    """Handle 500 errors."""
    return render_template('index.html', error="Internal server error"), 500
