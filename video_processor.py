import os
import json
import logging
import re
from moviepy.editor import VideoFileClip

def create_segmentation_script(transcript, output_dir):
    """
    Create a segmentation script that extracts one segment from the middle of the video.
    Returns the path to the script file.
    """
    try:
        script_path = os.path.join(output_dir, 'segmentation_script.json')
        
        # Find the middle of the transcript
        total_entries = len(transcript)
        middle_index = total_entries // 2
        
        # Get the middle entry
        middle_entry = transcript[middle_index]
        
        # Create a single segment from the middle entry
        segment = {
            'start_time': middle_entry['start'],
            'end_time': middle_entry['end'],
            'text': middle_entry['text'],
            'entries': [middle_entry],
            'filename': 'middle_segment.mp4'
        }
        
        # Write the segmentation script with single segment
        segments = [segment]
        with open(script_path, 'w') as f:
            json.dump(segments, f, indent=2)
        
        return script_path
        
    except Exception as e:
        logging.error(f"Error creating segmentation script: {str(e)}")
        return None

def process_video_segments(video_path, script_path, output_dir, output_filename=None):
    """
    Process video segments according to the segmentation script.
    Returns information about the generated segments.
    """
    try:
        # Load the segmentation script
        with open(script_path, 'r') as f:
            segments = json.load(f)
        
        # Load the video
        video = VideoFileClip(video_path)
        video_duration = video.duration
        
        segments_info = []
        
        # Process each segment
        for segment in segments:
            start_time = segment['start_time']
            end_time = segment['end_time']
            # Use provided filename if available, otherwise use default
            filename = output_filename if output_filename else segment['filename']
            
            # Ensure start and end times are within video duration
            if start_time >= video_duration:
                start_time = max(0, video_duration - 10)
            if end_time > video_duration:
                end_time = video_duration
            if end_time - start_time < 1:
                end_time = min(start_time + 1, video_duration)
                
            # Create the subclip
            subclip = video.subclip(start_time, end_time)
            
            # Save the subclip
            output_path = os.path.join(output_dir, filename)
            subclip.write_videofile(
                output_path,
                codec='libx264',
                audio_codec='aac',
                temp_audiofile='temp_audio.m4a',
                remove_temp=True,
                threads=2,
                preset='ultrafast'
            )
            
            # Add segment info
            segments_info.append({
                'filename': filename,
                'start_time': start_time,
                'end_time': end_time,
                'duration': end_time - start_time
            })
        
        # Close the video to release resources
        video.close()
        
        return segments_info
        
    except Exception as e:
        logging.error(f"Error processing video segments: {str(e)}")
        raise


