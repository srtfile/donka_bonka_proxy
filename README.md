# donka_bonka_proxy

Advanced M3U8 CORS proxy — deployable on Render.com in minutes.

## Deploy to Render

1. Upload this folder to a GitHub repo (public or private)
2. Go to https://render.com → New → Web Service
3. Connect your GitHub repo
4. Set:
   - **Name**: donka_bonka_proxy
   - **Start Command**: `python proxy.py`
   - **Plan**: Free
5. Click **Create Web Service**

Your proxy will be live at:
```
https://donka-bonka-proxy.onrender.com
```

## Usage

### Health check
```
GET /ping
```

### Proxy an M3U8
```
GET /proxy?url=BASE64_URL&headers=BASE64_HEADERS_JSON
```

### Encode a URL (JavaScript)
```js
const url = btoa("https://example.com/stream.m3u8");
const headers = btoa(JSON.stringify({ "Referer": "https://example.com" }));
const proxyUrl = `https://donka-bonka-proxy.onrender.com/proxy?url=${encodeURIComponent(url)}&headers=${encodeURIComponent(headers)}`;
```
