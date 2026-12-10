# The API, for a Hugging Face Docker Space (CPU, port 7860).
FROM python:3.11-slim
RUN useradd -m -u 1000 user
WORKDIR /home/user/app
ENV HF_HOME=/home/user/hf PYTHONUNBUFFERED=1

COPY backend/requirements.txt .
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

# Bake the model in, so a cold start does not download it.
RUN python -c "from transformers import ClapModel, ClapFeatureExtractor, AutoTokenizer as T; n='laion/larger_clap_music_and_speech'; [c.from_pretrained(n) for c in (ClapModel, ClapFeatureExtractor, T)]" \
 && chown -R user /home/user/hf
ENV HF_HUB_OFFLINE=1

COPY backend/app backend/app
COPY data/songs.jsonl data/index.npz data/projection.npz data/aliases.json data/map.json data/
USER user
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "7860"]
