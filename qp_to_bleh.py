import zipfile
import yaml
import os
import sys

def build_chart_text(qua_data):
    meta_fields = {
        'title':      f"{qua_data.get('Title', '')} - {qua_data.get('DifficultyName', '')}",
        'artist':     qua_data.get('Artist', ''),
        'album':      qua_data.get('Source', ''),
        'difficulty': qua_data.get('DifficultyName', ''),
        'mappedby':   qua_data.get('Creator', ''),
        'description': qua_data.get('Description') or f"{qua_data.get('Title', '')} [{qua_data.get('DifficultyName', '')}] mapped by {qua_data.get('Creator', '')}",
    }
    meta = '\n'.join(f"{k}: {v}" for k, v in meta_fields.items())

    hits = qua_data.get('HitObjects', [])

    notes = []
    for h in hits:
        if 'StartTime' not in h or 'Lane' not in h:
            continue
        lane = h['Lane'] - 1
        notes.append((h['StartTime'], lane))
        if 'EndTime' in h and h['EndTime']:
            notes.append((h['EndTime'], lane))

    notes.sort(key=lambda n: n[0])
    notes_text = '\n'.join(f"{lane}:{t}" for t, lane in notes)

    return meta + '\n---\n' + notes_text


def is_7k(qua_data):
    return qua_data.get('Mode') == 'Keys7'


def convert_qp_to_bleh(input_path, output_dir=None):
    input_dir = output_dir or os.path.dirname(os.path.abspath(input_path))

    with zipfile.ZipFile(input_path, 'r') as zf:
        names = zf.namelist()

        qua_files = [f for f in names if f.endswith('.qua')]
        if not qua_files:
            print(f"Skipping {input_path}: no .qua files found.")
            return

        first_qua = yaml.safe_load(zf.read(qua_files[0]))
        audio_file = first_qua.get('AudioFile')
        image_file = first_qua.get('BackgroundFile')

        audio_bytes = zf.read(audio_file) if audio_file and audio_file in names else None
        image_bytes = zf.read(image_file) if image_file and image_file in names else None

        for qua_path in qua_files:
            qua_data = yaml.safe_load(zf.read(qua_path))

            if is_7k(qua_data):
                print(f"Skipping {qua_path}: 7K map not supported.")
                continue

            chart_text = build_chart_text(qua_data)

            difficulty = qua_data.get('DifficultyName', 'unknown')
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            out_name = f"{base_name} - {difficulty}.bleh"
            out_path = os.path.join(input_dir, out_name)

            with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as out_zip:
                out_zip.writestr('blehchart', chart_text.encode('utf-8'))
                if audio_bytes:
                    out_zip.writestr('blehtrack', audio_bytes)
                if image_bytes:
                    out_zip.writestr('blehimg', image_bytes)

            print(f"Written: {out_path}")


def convert_folder_to_bleh(input_path, output_dir=None):
    files = os.listdir(input_path)
    qua_files = [f for f in files if f.endswith('.qua')]

    if not qua_files:
        print(f"Skipping {input_path}: no .qua files found.")
        return

    out_dir = output_dir or os.path.dirname(os.path.abspath(input_path))

    with open(os.path.join(input_path, qua_files[0]), 'r', encoding='utf-8') as f:
        first_qua = yaml.safe_load(f)
    audio_file = first_qua.get('AudioFile')
    image_file = first_qua.get('BackgroundFile')

    audio_path = os.path.join(input_path, audio_file) if audio_file else None
    image_path = os.path.join(input_path, image_file) if image_file else None

    audio_bytes = open(audio_path, 'rb').read() if audio_path and os.path.exists(audio_path) else None
    image_bytes = open(image_path, 'rb').read() if image_path and os.path.exists(image_path) else None

    for qua_name in qua_files:
        with open(os.path.join(input_path, qua_name), 'r', encoding='utf-8') as f:
            qua_data = yaml.safe_load(f)

        if is_7k(qua_data):
            print(f"Skipping {qua_name}: 7K map not supported.")
            continue

        chart_text = build_chart_text(qua_data)

        difficulty = qua_data.get('DifficultyName', 'unknown')
        base_name = os.path.basename(input_path.rstrip('/\\'))
        out_name = f"{base_name} - {difficulty}.bleh"
        out_path = os.path.join(out_dir, out_name)

        with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as out_zip:
            out_zip.writestr('blehchart', chart_text.encode('utf-8'))
            if audio_bytes:
                out_zip.writestr('blehtrack', audio_bytes)
            if image_bytes:
                out_zip.writestr('blehimg', image_bytes)

        print(f"Written: {out_path}")


def convert_batch(input_path):
    entries = os.listdir(input_path)
    for entry in entries:
        full_path = os.path.join(input_path, entry)
        if os.path.isdir(full_path):
            convert_folder_to_bleh(full_path, output_dir=input_path)
        elif entry.endswith('.qp'):
            convert_qp_to_bleh(full_path, output_dir=input_path)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print("Usage: python qp_to_bleh.py <input.qp | chart_folder | batch_folder>")
        sys.exit(1)

    input_path = sys.argv[1]

    if os.path.isfile(input_path):
        convert_qp_to_bleh(input_path)
    elif os.path.isdir(input_path):
        entries = os.listdir(input_path)
        has_qua = any(f.endswith('.qua') for f in entries)
        if has_qua:
            # It's a single chart folder
            convert_folder_to_bleh(input_path)
        else:
            # It's a batch folder containing chart folders or .qp files
            convert_batch(input_path)
    else:
        print("Input path does not exist.")
        sys.exit(1)