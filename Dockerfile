# Cloud-safe YouTube & TikTok transcript extractor (works on AWS, GCP, Render, Vercel & Docker without IP blocks).
FROM python:3.12-alpine

RUN adduser -D -u 1000 user
COPY dist/*.whl /tmp/
COPY bin/youtube-transcript /usr/local/bin/youtube-transcript
RUN pip install --no-cache-dir /tmp/*.whl && rm /tmp/*.whl \
    && chmod +x /usr/local/bin/youtube-transcript

USER user
WORKDIR /home/user
ENTRYPOINT ["youtube-transcript"]
CMD ["--help"]
