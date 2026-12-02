from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core import config, store
from app.core.responses import ok
from app.features.sparql.router import router as sparql_router
from app.features.search.router import router as search_router
from app.features.entity.router import router as entity_router
from app.features.qa.router import router as qa_router

app = FastAPI(title="KGMM API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (sparql_router, search_router, entity_router, qa_router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return ok({"store": config.STORE_MODE, "triples": store.triple_count()})


@app.post("/api/admin/reload")
def reload_data():
    store.reload()
    return ok({"triples": store.triple_count()})
