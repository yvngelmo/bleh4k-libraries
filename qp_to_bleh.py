import zipfile
import yaml
import os
import sys
import re


def sanitize_filename(name):
    return re.sub(r'[<>:"/\\|?*]', '-', name)


def read_file_bytes(path):
    return open(path, 'rb').read() if path and os.path.exists(path) else None


def write_bleh(out_path, chart_text, audio_bytes, image_bytes):
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as out_zip:
        out_zip.writestr('blehchart', chart_text.encode('utf-8'))
        if audio_bytes:
            out_zip.writestr('blehtrack', audio_bytes)
        if image_bytes:
            out_zip.writestr('blehimg', image_bytes)
    print(f"Written: {out_path}")


def build_chart_text(qua_data):
    meta_fields = {
        'title':       f"{qua_data.get('Title', '')} - {qua_data.get('DifficultyName', '')}",
        'artist':      qua_data.get('Artist', ''),
        'album':       qua_data.get('Source', ''),
        'difficulty':  qua_data.get('DifficultyName', ''),
        'mappedby':    qua_data.get('Creator', ''),
        'description': qua_data.get('Description') or f"{qua_data.get('Title', '')} [{qua_data.get('DifficultyName', '')}] mapped by {qua_data.get('Creator', '')}",
    }
    meta = '\n'.join(f"{k}: {v}" for k, v in meta_fields.items())

    notes = []
    for h in qua_data.get('HitObjects') or []:
        if 'StartTime' not in h or 'Lane' not in h:
            continue
        if not isinstance(h['StartTime'], (int, float)) or not isinstance(h['Lane'], (int, float)):
            continue
        lane = h['Lane'] - 1
        notes.append((h['StartTime'], lane))
        if h.get('EndTime') and isinstance(h['EndTime'], (int, float)) and h['EndTime'] > 0:
            notes.append((h['EndTime'], lane))

    notes.sort(key=lambda n: n[0])
    notes_text = '\n'.join(f"{lane}:{t}" for t, lane in notes)

    return meta + '\n---\n' + notes_text


def is_7k(qua_data):
    return qua_data.get('Mode') == 'Keys7'


def make_out_path(out_dir, qua_data):
    title = qua_data.get('Title', 'unknown')
    artist = qua_data.get('Artist', '')
    difficulty = qua_data.get('DifficultyName', 'unknown')
    song_name = sanitize_filename(f"{title} - {difficulty} [{artist}]")
    return os.path.join(out_dir, f"{song_name}.bleh")


def convert_qp_to_bleh(input_path, output_dir=None):
    out_dir = output_dir or os.path.dirname(os.path.abspath(input_path))

    with zipfile.ZipFile(input_path, 'r') as zf:
        names = zf.namelist()
        qua_files = [f for f in names if f.endswith('.qua')]

        if not qua_files:
            print(f"Skipping {input_path}: no .qua files found.")
            return

        first_qua = yaml.safe_load(zf.read(qua_files[0]))
        audio_file = first_qua.get('AudioFile')
        image_file = first_qua.get('BackgroundFile')

        if not audio_file or audio_file not in names:
            print(f"Skipping {input_path}: missing audio file.")
            return
        if not audio_file.lower().endswith('.mp3'):
            print(f"Skipping {input_path}: unsupported audio format ({audio_file}).")
            return
        if not image_file or image_file not in names:
            print(f"Skipping {input_path}: missing image file.")
            return

        audio_bytes = zf.read(audio_file)
        image_bytes = zf.read(image_file)

        for qua_path in qua_files:
            qua_data = yaml.safe_load(zf.read(qua_path))
            if is_7k(qua_data):
                print(f"Skipping {qua_path}: 7K map not supported.")
                continue
            out_path = make_out_path(out_dir, qua_data)
            write_bleh(out_path, build_chart_text(qua_data), audio_bytes, image_bytes)


def convert_folder_to_bleh(input_path, output_dir=None):
    files = os.listdir(input_path)
    qua_files = [f for f in files if f.endswith('.qua')]

    if not qua_files:
        print(f"Skipping {input_path}: no .qua files found.")
        return

    out_dir = output_dir or os.path.dirname(os.path.abspath(input_path))

    first_qua = yaml.safe_load(open(os.path.join(input_path, qua_files[0]), 'r', encoding='utf-8'))
    audio_file = first_qua.get('AudioFile')
    image_file = first_qua.get('BackgroundFile')

    if not audio_file or not os.path.exists(os.path.join(input_path, audio_file)):
        print(f"Skipping {input_path}: missing audio file.")
        return
    if not audio_file.lower().endswith('.mp3'):
        print(f"Skipping {input_path}: unsupported audio format ({audio_file}).")
        return
    if not image_file or not os.path.exists(os.path.join(input_path, image_file)):
        print(f"Skipping {input_path}: missing image file.")
        return

    audio_bytes = read_file_bytes(os.path.join(input_path, audio_file))
    image_bytes = read_file_bytes(os.path.join(input_path, image_file))

    for qua_name in qua_files:
        qua_data = yaml.safe_load(open(os.path.join(input_path, qua_name), 'r', encoding='utf-8'))
        if is_7k(qua_data):
            print(f"Skipping {qua_name}: 7K map not supported.")
            continue
        out_path = make_out_path(out_dir, qua_data)
        write_bleh(out_path, build_chart_text(qua_data), audio_bytes, image_bytes)


def convert_batch(input_path):
    out_dir = os.path.dirname(os.path.abspath(__file__))
    for entry in os.listdir(input_path):
        full_path = os.path.join(input_path, entry)
        if os.path.isdir(full_path):
            convert_folder_to_bleh(full_path, output_dir=out_dir)
        elif entry.endswith('.qp'):
            convert_qp_to_bleh(full_path, output_dir=out_dir)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: python qp_to_bleh.py <input.qp | chart_folder | batch_folder>")
        sys.exit(1)

    input_path = sys.argv[1]

    if os.path.isfile(input_path):
        convert_qp_to_bleh(input_path)
    elif os.path.isdir(input_path):
        has_qua = any(f.endswith('.qua') for f in os.listdir(input_path))
        if has_qua:
            convert_folder_to_bleh(input_path)
        else:
            convert_batch(input_path)
    else:
        print("Input path does not exist.")
        sys.exit(1)