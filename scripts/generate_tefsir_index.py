#!/usr/bin/env python3
"""
Generate aggregated tefsir index for fallback: uploads/quran-tefsir/tefsir_data.json

This script scans `uploads/tefsir/{lang}/{folder}/text/{surah}.json` for all
sources defined in `backend.routes.quran.TAFSIR_SOURCES` and merges ayah-level
texts into a single JSON structure used by the backend fallback loader.
"""
import os
import sys
import json


def main():
    # backend_root: /.../backend
    backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # project_root: parent of backend (so 'backend' is importable)
    project_root = os.path.dirname(backend_root)
    sys.path.insert(0, project_root)

    # Try to extract TAFSIR_SOURCES from the routes file without importing
    import ast
    routes_file = os.path.join(backend_root, 'routes', 'quran.py')
    if not os.path.isfile(routes_file):
        print(f"routes file not found: {routes_file}")
        return 1

    try:
        with open(routes_file, 'r', encoding='utf-8') as f:
            src = f.read()
        mod = ast.parse(src, filename=routes_file)
        TAFSIR_SOURCES = None
        for node in mod.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if getattr(target, 'id', None) == 'TAFSIR_SOURCES':
                        TAFSIR_SOURCES = ast.literal_eval(node.value)
                        break
            if TAFSIR_SOURCES is not None:
                break
        if TAFSIR_SOURCES is None:
            print('TAFSIR_SOURCES not found in routes/quran.py')
            return 1
    except Exception as e:
        print(f"Failed to parse TAFSIR_SOURCES: {e}")
        return 1

    uploads_dir = os.path.join(backend_root, 'uploads')
    out_dir = os.path.join(uploads_dir, 'quran-tefsir')
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, 'tefsir_data.json')

    aggregated = {'surahs': {}}

    for key, info in TAFSIR_SOURCES.items():
        lang = info.get('lang')
        folder = info.get('folder')
        if not lang or not folder:
            continue

        text_dir = os.path.join(uploads_dir, 'tefsir', lang, folder, 'text')
        if not os.path.isdir(text_dir):
            # skip missing sources
            continue

        for fname in os.listdir(text_dir):
            if not fname.endswith('.json'):
                continue
            surah = os.path.splitext(fname)[0]
            try:
                with open(os.path.join(text_dir, fname), 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except Exception as e:
                print(f"Failed to read {fname} for {key}: {e}")
                continue

            ayahs = data.get('ayahs', [])
            if not ayahs:
                continue

            if surah not in aggregated['surahs']:
                aggregated['surahs'][surah] = {'ayahs': {}}

            for item in ayahs:
                ayah_no = str(item.get('ayah'))
                text = item.get('text', '').strip()
                if not text:
                    continue

                ayah_entry = aggregated['surahs'][surah]['ayahs'].setdefault(ayah_no, {})
                # store under the TAFSIR_SOURCES key (e.g., 'ar-baghawi', 'tr-diyanet_kuranyolu')
                ayah_entry[key] = text

    try:
        with open(out_file, 'w', encoding='utf-8') as f:
            json.dump(aggregated, f, ensure_ascii=False, indent=2)
        print(f"Aggregated tefsir index written to: {out_file}")
    except Exception as e:
        print(f"Failed to write output file: {e}")
        return 1

    return 0


if __name__ == '__main__':
    sys.exit(main())
