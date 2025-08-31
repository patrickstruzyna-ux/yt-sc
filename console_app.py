import os
import sys
import logging
import tempfile
import json
from youtube_utils import extract_transcript, download_youtube_video, is_valid_youtube_url, extract_video_id
from video_processor import create_segmentation_script, process_video_segments
from database_handler import DatabaseHandler

def setup_directories():
    """Setup all necessary directories."""
    temp_dir = os.path.join(tempfile.gettempdir(), 'youtube_segmenter')
    output_dir = os.path.join(os.getcwd(), 'output')
    archive_dir = os.path.join(os.getcwd(), 'archive')
    
    # Create specific subdirectories in archive
    original_videos_dir = os.path.join(archive_dir, 'original_videos')
    subtitles_dir = os.path.join(archive_dir, 'subtitles')
    segments_dir = os.path.join(archive_dir, 'segments')
    
    # Create all directories
    for directory in [temp_dir, output_dir, original_videos_dir, subtitles_dir, segments_dir]:
        os.makedirs(directory, exist_ok=True)
    
    return {
        'temp': temp_dir,
        'output': output_dir,
        'original_videos': original_videos_dir,
        'subtitles': subtitles_dir,
        'segments': segments_dir
    }

def process_video(youtube_url, dirs, db_handler):
    """Process a YouTube video and extract middle segment."""
    try:
        print(f"\nProcessing URL: {youtube_url}")
        video_id = extract_video_id(youtube_url)
        
        # Extract transcript
        transcript = extract_transcript(youtube_url)
        if not transcript:
            print("Error: Could not extract transcript from this video")
            return False
        
        # Save original transcript
        subtitle_path = os.path.join(dirs['subtitles'], f'{video_id}_transcript.json')
        with open(subtitle_path, 'w', encoding='utf-8') as f:
            json.dump(transcript, f, ensure_ascii=False, indent=2)
        
        # Create segmentation script
        script_path = create_segmentation_script(transcript, dirs['temp'])
        if not script_path:
            print("Error: Failed to create segmentation script")
            return False
        
        # Download video
        temp_video_path = download_youtube_video(youtube_url, dirs['temp'])
        if not temp_video_path:
            print("Error: Failed to download video")
            return False
        
        # Move original video to archive
        original_video_path = os.path.join(dirs['original_videos'], f'{video_id}.mp4')
        import shutil
        shutil.copy2(temp_video_path, original_video_path)
        
        # Process video segment
        segment_filename = f'{video_id}_md.mp4'
        segments_info = process_video_segments(temp_video_path, script_path, dirs['segments'], segment_filename)
        if not segments_info:
            print("Error: Failed to process video segment")
            return False
        
        # Get the segment path
        segment_path = os.path.join(dirs['segments'], segment_filename)
        
        # Add entry to database
        db_id = db_handler.add_processed_video(
            youtube_url=youtube_url,
            youtube_id=video_id,
            original_path=original_video_path,
            subtitle_path=subtitle_path,
            segment_path=segment_path
        )
        
        # Get the middle segment text from transcript
        middle_index = len(transcript) // 2
        middle_segment_text = transcript[middle_index]['text']
        
        # Get the database entry
        db_entry = db_handler.get_video_entry(db_id)
        
        # Display results
        print("\n=== Extracted Segment Text ===")
        print(middle_segment_text)
        print("\n=== Database Entry ===")
        print(f"ID: {db_entry[0]}")
        print(f"YouTube ID: {db_entry[1]}")
        print(f"YouTube URL: {db_entry[2]}")
        print(f"Original Video: {db_entry[3]}")
        print(f"Subtitle File: {db_entry[4]}")
        print(f"Segment File: {db_entry[5]}")
        print(f"Processing Date: {db_entry[6]}")
        print(f"Chat ID: {db_entry[7] or 'None'}")
        
        return True
        
    except Exception as e:
        print(f"Error processing video: {str(e)}")
        return False

def cleanup(temp_dir):
    """Clean up temporary files."""
    try:
        if os.path.exists(temp_dir):
            import shutil
            shutil.rmtree(temp_dir)
        print("\nCleanup completed successfully")
    except Exception as e:
        print(f"Error during cleanup: {str(e)}")

def main():
    """Main function to handle both CLI and interactive modes."""
    dirs = setup_directories()
    db_handler = DatabaseHandler()

    # Check if URL was provided as command line argument
    if len(sys.argv) > 1:
        url = sys.argv[1]
        if not is_valid_youtube_url(url):
            print("Error: Invalid YouTube URL")
            sys.exit(1)
            
        success = process_video(url, dirs, db_handler)
        if success:
            print("\nProcessing completed successfully!")
        else:
            print("\nProcessing failed!")
        sys.exit(0)

    # If no URL provided, start interactive menu
    while True:
        print("\n=== YouTube Video Segment Extractor ===")
        print("1. Process YouTube Video")
        print("2. Clean up temporary files")
        print("3. Exit")
        
        choice = input("\nEnter your choice (1-3): ")
        
        if choice == '1':
            url = input("\nEnter YouTube URL: ")
            if not is_valid_youtube_url(url):
                print("Error: Invalid YouTube URL")
                continue
                
            success = process_video(url, dirs, db_handler)
            if success:
                print("\nProcessing completed successfully!")
            
        elif choice == '2':
            cleanup(dirs['temp'])
            
        elif choice == '3':
            print("\nExiting...")
            cleanup(dirs['temp'])
            sys.exit(0)
            
        else:
            print("\nInvalid choice. Please try again.")

if __name__ == "__main__":
    main()



