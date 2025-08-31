import sys
from console_app import setup_directories, process_video, cleanup

def main():
    """Direct video processing script."""
    if len(sys.argv) != 2:
        print("Usage: python process_video.py <youtube_url>")
        sys.exit(1)
        
    youtube_url = sys.argv[1]
    temp_dir, output_dir = setup_directories()
    
    try:
        success = process_video(youtube_url, temp_dir, output_dir)
        if success:
            print("\nProcessing completed successfully!")
        else:
            print("\nProcessing failed!")
    finally:
        cleanup(temp_dir)

if __name__ == "__main__":
    main()