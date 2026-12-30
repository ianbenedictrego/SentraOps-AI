from fastapi import FastAPI, Query

app = FastAPI(title="recommendation")

RELATED = {
    "laptop": ["mouse", "keyboard"],
    "mouse": ["keyboard"],
    "keyboard": ["mouse", "monitor"],
    "monitor": ["laptop"],
}


@app.get("/health")
async def health():
    return {"status": "ok", "service": "recommendation"}


@app.get("/recommendations")
async def recommendations(sku: list[str] = Query(min_length=1)):
    suggestions = []
    for item in sku:
        for related in RELATED.get(item, []):
            if related not in sku and related not in suggestions:
                suggestions.append(related)
    return {"recommendations": suggestions}