import os
import re

def apply_theme():
    template_dir = 'src/templates'
    print(f"🚀 Starting Lector Theme migration in {template_dir}...")
    
    # 1. Update <div class="card">
    card_pattern = re.compile(r'<div class="card">')
    card_replacement = r'<div class="card border-0 shadow-sm mb-4">'
    
    # 2. Update <div class="card-header">
    header_pattern = re.compile(r'<div class="card-header">')
    header_replacement = r'<div class="card-header bg-white py-3 border-0 d-flex justify-content-between align-items-center">'
    
    # 3. Update <table> to include table-dark-header
    # Matches <table ... id="..." class="table ..."> and adds table-dark-header
    table_pattern = re.compile(r'<table (.*?)class="table (.*?)"')
    table_replacement = r'<table \1class="table table-dark-header \2"'
    
    # 4. Remove table-light thead
    thead_pattern = re.compile(r'<thead class="table-light">')
    thead_replacement = r'<thead>'

    # 5. Remove text-dark classes to let theme handle it
    text_dark_pattern = re.compile(r'text-dark')
    text_dark_replacement = r''
    
    # 6. Remove bg-light classes
    bg_light_pattern = re.compile(r'bg-light')
    bg_light_replacement = r''
    
    # 7. Convert btn-outline-* to btn-white for table actions if needed, 
    # but the CSS now handles outline buttons too.

    files_processed = 0
    changes_made = 0

    for root, dirs, files in os.walk(template_dir):
        for file in files:
            if file.endswith('.html'):
                file_path = os.path.join(root, file)
                # Skip layout files if needed, but here we want consistency
                if 'base.html' in file_path or 'dashboard.html' in file_path:
                    continue
                    
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                new_content = content
                new_content = card_pattern.sub(card_replacement, new_content)
                new_content = header_pattern.sub(header_replacement, new_content)
                new_content = table_pattern.sub(table_replacement, new_content)
                new_content = thead_pattern.sub(thead_replacement, new_content)
                new_content = text_dark_pattern.sub(text_dark_replacement, new_content)
                new_content = bg_light_pattern.sub(bg_light_replacement, new_content)
                
                # 8. Aggressive: Remove any inline background-color if it exists (very rare but possible)
                new_content = re.sub(r'style="background-color:\s*#ffffff;?"', '', new_content, flags=re.IGNORECASE)
                new_content = re.sub(r'style="background:\s*white;?"', '', new_content, flags=re.IGNORECASE)
                
                # 9. Clean up any remaining table-light
                new_content = re.sub(r'table-light', '', new_content)
                
                # 10. NUCLEAR: Wipe out all conflicting Bootstrap utility classes
                new_content = re.sub(r'\s+bg-(white|light|body|surface)', '', new_content)
                new_content = re.sub(r'\s+table-(light|white)', '', new_content)
                new_content = re.sub(r'\s+text-(dark|black-50|black)', '', new_content)
                
                # 11. Remove any hardcoded style="background..." if it's not a gradient
                new_content = re.sub(r'style="background-color:\s*(?!linear-gradient)[^"]+"', '', new_content, flags=re.IGNORECASE)
                new_content = re.sub(r'style="background:\s*(?!linear-gradient)[^"]+"', '', new_content, flags=re.IGNORECASE)
                new_content = re.sub(r'style="color:\s*[^"]+"', '', new_content, flags=re.IGNORECASE)
                
                if new_content != content:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(new_content)
                    print(f"✅ Updated: {file}")
                    changes_made += 1
                files_processed += 1

    print(f"\n✨ Done! Processed {files_processed} files, updated {changes_made} files.")

if __name__ == '__main__':
    apply_theme()
