from django.shortcuts import render
from django.http import JsonResponse
from django.conf import settings
import os
import subprocess
import uuid

# Helper to convert audio to wav 48kHz mono
def convert_to_wav(input_path, output_path):
    command = [
        'ffmpeg', '-y', '-i', input_path, '-ar', '48000', '-ac', '1', output_path
    ]
    subprocess.run(command, check=True, shell=True)

def index(request):
    if request.method == 'POST' and request.FILES.get('audio_file'):
        audio_file = request.FILES['audio_file']

        # 1. Save the uploaded file inside MEDIA_ROOT/uploads/
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        uploaded_filepath = os.path.join(upload_dir, audio_file.name)

        with open(uploaded_filepath, 'wb+') as destination:
            for chunk in audio_file.chunks():
                destination.write(chunk)

        # Convert to .wav mono if needed
        base, ext = os.path.splitext(uploaded_filepath)
        if ext.lower() != '.wav':
            wav_filepath = base + '_' + str(uuid.uuid4())[:8] + '.wav'
            try:
                convert_to_wav(uploaded_filepath, wav_filepath)
            except Exception as e:
                return JsonResponse({'status': 'error', 'message': f'ffmpeg conversion failed: {e}'})
        else:
            # Always convert to mono to avoid TooWide error
            wav_filepath = base + '_' + str(uuid.uuid4())[:8] + '_mono.wav'
            try:
                convert_to_wav(uploaded_filepath, wav_filepath)
            except Exception as e:
                return JsonResponse({'status': 'error', 'message': f'ffmpeg conversion failed: {e}'})

        # 2. Process with deep-filter.exe, output to MEDIA_ROOT/processed/
        processed_dir = os.path.join(settings.MEDIA_ROOT, 'processed')
        os.makedirs(processed_dir, exist_ok=True)
        deep_filter_path = os.path.abspath(os.path.join('DeepFilterNet-main', 'target', 'release', 'deep-filter.exe'))
        command = [
            deep_filter_path,
            wav_filepath,
            '-o', processed_dir
        ]

        try:
            subprocess.run(command, check=True, shell=True)
            output_filename = os.path.basename(wav_filepath)
            processed_filepath = os.path.join(processed_dir, output_filename)
            cleaned_audio_url = os.path.join(settings.MEDIA_URL, 'processed', output_filename)
            original_audio_url = os.path.join(settings.MEDIA_URL, 'uploads', audio_file.name)

            if os.path.exists(processed_filepath):
                return JsonResponse({
                    'status': 'success',
                    'original_url': original_audio_url,
                    'cleaned_audio_url': cleaned_audio_url
                })
            else:
                return JsonResponse({'status': 'error', 'message': 'Processed file not found.'})

        except subprocess.CalledProcessError as e:
            return JsonResponse({'status': 'error', 'message': f'Error during processing: {e}'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})

    return render(request, 'main/index.html')