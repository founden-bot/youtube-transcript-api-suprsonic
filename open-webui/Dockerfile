FROM ghcr.io/open-webui/open-webui:main
COPY . /src
RUN pip install --no-cache-dir /src \
 && echo "import youtube_transcript_api_suprsonic as s; s.install()" > "$(python -c 'import site; print(site.getsitepackages()[0])')/sitecustomize.py"
