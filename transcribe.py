import os
import re
import datetime
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi

def sanitize_filename(title):
    return re.sub(r'[\\/*?:"<>|]', "", title).strip()

def get_detailed_metadata(v_id):
    ydl_opts = {
        'skip_download': True,
        'quiet': True,
        'no_warnings': True
    }
    url = f"https://www.youtube.com/watch?v={v_id}"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
            raw_date = info.get('upload_date', '')
            formatted_date = raw_date
            if raw_date and len(raw_date) == 8:
                formatted_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"
                
            return {
                'id': v_id,
                'title': info.get('title', 'Untitled Video'),
                'url': url,
                'uploader': info.get('uploader', 'Unknown'),
                'upload_date': formatted_date,
                'description': info.get('description', 'No description available.').strip()
            }
        except Exception:
            return {
                'id': v_id,
                'title': 'Untitled Video',
                'url': url,
                'uploader': 'Unknown',
                'upload_date': 'Unknown',
                'description': 'Failed to fetch detailed metadata.'
            }

def generate_yaml_header(meta):
    header = "---\n"
    header += f"Title: {meta['title']}\n"
    header += f"URL: {meta['url']}\n"
    header += f"Uploader: {meta['uploader']}\n"
    header += f"Upload Date: {meta['upload_date']}\n"
    header += "Description: |\n"
    
    # Indent description lines properly for YAML block scalar compliance
    desc_lines = meta['description'].split('\n')
    for line in desc_lines:
        header += f"  {line}\n"
    header += "---\n\n"
    return header

def fetch_transcript(v_id, interval_seconds, api):
    try:
        transcript = api.fetch(v_id, languages=['ar', 'en'])
        output_text = ""
        
        if interval_seconds:
            current_interval = -1
            interval_text_buffer = []
            
            for entry in transcript:
                entry_interval = int(entry.start // interval_seconds)
                if entry_interval != current_interval:
                    if interval_text_buffer:
                        actual_start_seconds = current_interval * interval_seconds
                        formatted_time = str(datetime.timedelta(seconds=actual_start_seconds))
                        output_text += f"[{formatted_time}]: {' '.join(interval_text_buffer)}\n\n"
                    current_interval = entry_interval
                    interval_text_buffer = [entry.text]
                else:
                    interval_text_buffer.append(entry.text)
                    
            if interval_text_buffer:
                actual_start_seconds = current_interval * interval_seconds
                formatted_time = str(datetime.timedelta(seconds=actual_start_seconds))
                output_text += f"[{formatted_time}]: {' '.join(interval_text_buffer)}\n\n"
        else:
            output_text = " ".join([entry.text for entry in transcript]) + "\n\n"
            
        return output_text
    except Exception:
        return None

def main():
    print("--- Advanced Automated YouTube Transcript Extractor ---")
    api = YouTubeTranscriptApi()
    ydl_opts = {
        'extract_flat': True,
        'skip_download': True,
        'quiet': True
    }

    while True:
        print("\n==================================================")
        print("Enter YouTube video or playlist URLs one by one.")
        print("Press Enter on an empty line when you are done adding URLs (or type 'exit' to quit):")
        
        urls = []
        is_exit = False
        while True:
            url_line = input("> ").strip()
            if url_line.lower() == 'exit':
                is_exit = True
                break
            if not url_line:
                break
            urls.append(url_line)
            
        if is_exit:
            print("Exiting script. Goodbye!")
            break
            
        if not urls:
            print("No URLs provided. Restarting session.")
            continue
            
        interval_input = input("\nEnter timestamp interval in seconds (e.g., 60, or press Enter for pure text):\n> ")
        interval_seconds = int(interval_input) if interval_input.strip().isdigit() else None
        
        path_input = input("\nEnter output directory path (Press Enter for script directory):\n> ").strip()
        
        if path_input:
            base_dir = os.path.abspath(path_input)
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            
        os.makedirs(base_dir, exist_ok=True)
        
        print(f"\nTarget Directory: {base_dir}")
        print("[1/2] Processing URLs...")
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            for url in urls:
                try:
                    info = ydl.extract_info(url, download=False)
                    
                    if 'entries' in info:
                        playlist_title = info.get('title', 'Untitled Playlist')
                        safe_playlist_title = sanitize_filename(playlist_title)
                        
                        playlist_dir = os.path.join(base_dir, safe_playlist_title)
                        os.makedirs(playlist_dir, exist_ok=True)
                        
                        print(f"\nProcessing Playlist: {playlist_title}")
                        print(f" -> Created Folder: /{safe_playlist_title}")
                        
                        bundle_filename = f"_Bundle_{safe_playlist_title}.md"
                        bundle_path = os.path.join(playlist_dir, bundle_filename)
                        bundle_text = f"# Playlist Bundle: {playlist_title}\n\n"
                        
                        entries = list(info['entries'])
                        total_videos = len(entries)
                        
                        for index, entry in enumerate(entries, 1):
                            if not entry:
                                continue
                            v_id = entry.get('id')
                            
                            # Fetch rich metadata for playlist items
                            meta = get_detailed_metadata(v_id)
                            print(f"  [{index}/{total_videos}] Fetching Metadata & Transcript: {meta['title']}")
                            
                            text_content = fetch_transcript(v_id, interval_seconds, api)
                            
                            if text_content:
                                yaml_header = generate_yaml_header(meta)
                                safe_v_title = sanitize_filename(meta['title'])
                                v_filename = f"{safe_v_title}.md"
                                v_path = os.path.join(playlist_dir, v_filename)
                                
                                # Write individual file with YAML header
                                with open(v_path, "w", encoding="utf-8") as f:
                                    f.write(yaml_header + text_content)
                                
                                # Append to bundle with clear markdown structuring
                                bundle_text += f"## {meta['title']}\n"
                                bundle_text += f"Source URL: {meta['url']}\n\n"
                                bundle_text += f"{text_content}\n\n---\n\n"
                                print(f"    -> Saved individual file inside folder: {v_filename}")
                            else:
                                print(f"    -> Skipped: No transcript available")
                        
                        with open(bundle_path, "w", encoding="utf-8") as f:
                            f.write(bundle_text)
                        print(f" -> Saved playlist bundle inside folder: {bundle_filename}")
                        
                    else:
                        v_id = info.get('id')
                        meta = get_detailed_metadata(v_id)
                        print(f"\nProcessing Single Video: {meta['title']}")
                        
                        text_content = fetch_transcript(v_id, interval_seconds, api)
                        if text_content:
                            yaml_header = generate_yaml_header(meta)
                            safe_v_title = sanitize_filename(meta['title'])
                            v_path = os.path.join(base_dir, f"{safe_v_title}.md")
                            
                            with open(v_path, "w", encoding="utf-8") as f:
                                f.write(yaml_header + text_content)
                            print(f" -> Saved successfully in base directory: {safe_v_title}.md")
                        else:
                            print(f" -> Error: No transcript available for this video.")
                            
                except Exception as e:
                    print(f"Error parsing URL {url}: {e}")

        print("\n[2/2] Batch tasks completed successfully!")

if __name__ == "__main__":
    main()