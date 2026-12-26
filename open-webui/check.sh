set -e
docker build -q -t webui -f open-webui/Dockerfile .
docker run -d --name webui -p 3000:8080 -e SUPRSONIC_API_KEY -e WEBUI_AUTH=False webui
for i in $(seq 60); do curl -fs localhost:3000/health && break; sleep 3; done; echo
T=$(curl -s -X POST localhost:3000/api/v1/auths/signin -H 'Content-Type: application/json' -d '{"email":"","password":""}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -s -X POST "localhost:3000/api/v1/retrieval/process/youtube" -H "Authorization: Bearer $T" -H 'Content-Type: application/json' -d '{"url":"https://www.youtube.com/watch?v=aircAruvnKk"}' | head -c 900; echo
docker logs webui 2>&1 | grep -i "suprsonic\|youtube" | tail -5
docker run --rm --entrypoint python ghcr.io/open-webui/open-webui:main -c "from open_webui.retrieval.loaders.youtube import YoutubeLoader; print(len(YoutubeLoader('https://www.youtube.com/watch?v=aircAruvnKk').load()))" 2>&1 | tail -1
