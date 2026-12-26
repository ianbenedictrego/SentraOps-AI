from fastapi import FastAPI

app = FastAPI(
    title="SentraOps", description="AI-powered microservices incident detection and investigation platform"
)

@app.get("/")
async def root():
    return {"message": "Welcome to SentraOps AI"}

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "sentraops-backend"
    }
