import os
import re
import logging
from urllib.parse import urlparse, parse_qs
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled
import yt_dlp

def is_valid_youtube_url(url):
    """
    Validate if the given URL is a valid YouTube URL.
    Returns the video ID if valid, None otherwise.
    """
    youtube_regex = (
        r'(https?://)?(www\.)?'
        '(youtube|youtu|youtube-nocookie)\.(com|be)/'
        '(watch\?v=|embed/|v/|.+\?v=)?([^&=%\?]{11})')
    
    match = re.match(youtube_regex, url)
    return bool(match)

def extract_video_id(youtube_url):
    """Extract video ID from YouTube URL."""
    # Regular expression to match YouTube video IDs
    patterns = [
        r'(?:v=|/videos/|embed/|youtu.be/|/v/|/e/|watch\?v=|&v=)([^#&?\n]*)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, youtube_url)
        if match:
            return match.group(1)
    
    return None

def extract_transcript(youtube_url):
    """
    Extract transcript with timestamps from a YouTube video.
    Returns a list of transcript segments or None if not available.
    """
    try:
        video_id = extract_video_id(youtube_url)
        
        if not video_id:
            raise ValueError("Could not extract video ID from URL")
        
        # Try to get transcripts in these languages in order of preference
        languages = ['de', 'en']  # First German, then English
        transcript = None
        
        # Try each language until we find a transcript
        for lang in languages:
            try:
                transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=[lang])
                logging.info(f"Found transcript in language: {lang}")
                break  # Found a transcript, exit loop
            except Exception as lang_error:
                logging.debug(f"No transcript found for language {lang}: {str(lang_error)}")
                continue
        
        # If we couldn't find a transcript in any of our languages
        if not transcript:
            # Try one more time with language auto-detection
            transcript = YouTubeTranscriptApi.get_transcript(video_id)
        
        # If we still don't have a transcript, raise an exception
        if not transcript:
            raise NoTranscriptFound("No transcript found in any supported language")
            
        # Process transcript to make it more useful for segmentation
        processed_transcript = []
        for i, entry in enumerate(transcript):
            segment = {
                'index': i,
                'text': entry['text'],
                'start': entry['start'],
                'duration': entry['duration'],
                'end': entry['start'] + entry['duration']
            }
            processed_transcript.append(segment)
        
        return processed_transcript
        
    except (NoTranscriptFound, TranscriptsDisabled) as e:
        logging.error(f"No transcript available: {str(e)}")
        return None
    except Exception as e:
        logging.error(f"Error extracting transcript: {str(e)}")
        return None

def download_youtube_video(youtube_url, output_dir):
    """
    Download a YouTube video using yt-dlp.
    Returns the path to the downloaded video file or None if failed.
    """
    try:
        # Configure yt-dlp options for more resilient downloading
        ydl_opts = {
            'format': 'best[ext=mp4]/best',  # Prefer mp4 format
            'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
            'noplaylist': True,
            'quiet': False,
            'no_warnings': False,
            'geo_bypass': True,  # Try to bypass geo-restrictions
            'geo_bypass_country': 'DE',  # Use Germany as proxy location if needed
            'socket_timeout': 30,  # Increase timeout for connections
            'retries': 10,  # Increase retry count
            'fragment_retries': 10,  # Also retry for fragments
            'skip_download': False,
            'hls_prefer_native': True,  # Use native HLS implementation
            'http_headers': {  # Add some headers to look more like a browser
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'DNT': '1',
                'Connection': 'keep-alive',
            }
        }
        
        # Log the download attempt
        logging.info(f"Attempting to download video: {youtube_url}")
        
        # Download the video
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(youtube_url, download=True)
            video_id = info.get('id')
            ext = info.get('ext', 'mp4')
            
            # Construct the output path
            video_path = os.path.join(output_dir, f"{video_id}.{ext}")
            
            # Verify the file exists
            if os.path.exists(video_path):
                logging.info(f"Successfully downloaded video to: {video_path}")
                return video_path
            else:
                logging.error(f"Downloaded file not found at {video_path}")
                return None
    
    except Exception as e:
        logging.error(f"Error downloading video: {str(e)}")
        
        # Provide more detailed error information
        if "HTTP Error 403" in str(e):
            logging.error("YouTube is blocking our download request. This might be due to region restrictions or rate limiting.")
        elif "ERROR: unable to download" in str(e):
            logging.error("Failed to download the video. YouTube might have updated their API or security measures.")
        
        return None

