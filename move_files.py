import os
import shutil

source_dir = 'telegram-bot'
dest_dir = '.'

# Get list of all files and folders in the nested directory
files = os.listdir(source_dir)

for file in files:
    source_path = os.path.join(source_dir, file)
    dest_path = os.path.join(dest_dir, file)
    
    # Check if destination already exists (e.g., .gitignore might be in both)
    if os.path.exists(dest_path):
        if os.path.isdir(dest_path):
            # If it's a directory and exists, we skip it or handle it
            # In this case, we just want to move everything
            print(f"Skipping {file}, already exists in destination.")
            continue
        else:
            os.remove(dest_path)
            
    shutil.move(source_path, dest_path)
    print(f"Moved {file}")

# Try to move hidden files (starting with .) manually if they weren't caught
# although os.listdir usually catches them on Windows.

# Remove the now empty folder
try:
    os.rmdir(source_dir)
    print(f"Removed empty directory {source_dir}")
except Exception as e:
    print(f"Could not remove directory: {e}")
