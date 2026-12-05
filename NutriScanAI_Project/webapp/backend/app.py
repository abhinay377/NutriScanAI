"""NutriScan AI backend - serves the web page and the API.

Run (from the webapp/ folder):   uvicorn backend.app:app --port 8000
Open:  http://localhost:8000
Put the trained file at  models/nutriscan_unified.pth  (exported by Phase 5).
"""
import io, os, sys
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import nutrition_engine as ne  # noqa: E402

MODEL_PATH = Path(os.getenv("NUTRISCAN_MODEL", ROOT / "models" / "nutriscan_unified.pth"))
MAX_UPLOAD = 10 * 1024 * 1024
app = FastAPI(title="NutriScan AI")
_state = {}


def build_model(arch, n):
    """Must match build_model() in the training notebooks."""
    import torch.nn as nn
    from torchvision import models
    if arch == "efficientnet_b0":
        m = models.efficientnet_b0(weights=None)
        m.classifier = nn.Sequential(nn.Dropout(0.3), nn.Linear(m.classifier[1].in_features, n))
    elif arch == "efficientnet_v2_s":
        m = models.efficientnet_v2_s(weights=None)
        m.classifier = nn.Sequential(nn.Dropout(0.3), nn.Linear(m.classifier[1].in_features, n))
    elif arch == "convnext_tiny":
        m = models.convnext_tiny(weights=None)
        m.classifier[2] = nn.Linear(m.classifier[2].in_features, n)
    else:
        raise ValueError(f"unknown arch {arch}")
    return m


def get_model():
    if "model" in _state:
        return _state
    if not MODEL_PATH.exists():
        raise HTTPException(503, "Model file not found. Put nutriscan_unified.pth in webapp/models/ "
                                 "- you can still search dishes by name.")
    import torch
    from torchvision import transforms
    ck = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    names = ck["class_names"]
    model = build_model(ck.get("arch", "efficientnet_b0"), len(names))
    model.load_state_dict(ck["model_state_dict"]); model.eval()
    size = ck.get("img_size", 224)
    _state.update(model=model, names=names, T=float(ck.get("temperature", 1.0)),
                  thr=float(ck.get("conf_threshold", 0.5)), metrics=ck.get("metrics", {}),
                  tf=transforms.Compose([transforms.Resize(int(size * 1.14)), transforms.CenterCrop(size),
                                         transforms.ToTensor(),
                                         transforms.Normalize(ck.get("mean", [0.485, 0.456, 0.406]),
                                                              ck.get("std", [0.229, 0.224, 0.225]))]))
    return _state


def _conds(s):
    return [c for c in (s or "").split(",") if c in ne.CONDITIONS]


def _servings(v):
    return min(4.0, max(0.25, float(v)))


@app.get("/api/health")
def health():
    return {"model_file": MODEL_PATH.exists(), "model_loaded": "model" in _state,
            "conditions": ne.CONDITIONS, "dishes_with_numbers": len(ne.dish_names())}


@app.get("/api/conditions")
def conditions():
    """Page 1 loads the disease list from here (built-in + your own)."""
    out = []
    for k, v in ne.CONDITIONS.items():
        c = ne.CUSTOM.get(k)
        out.append({"key": k, "label": v, "about": ne.CONDITION_INFO[k][0], "watch": ne.CONDITION_INFO[k][1],
                    "custom": bool(c), "limits": c["limits"] if c else {}, "avoid": c["avoid"] if c else [],
                    "limit": c["limit"] if c else []})
    return out


@app.get("/api/condition-options")
def condition_options():
    return {"tags": ne.TAG_LABELS, "limits": ne.LIMIT_LABELS}


@app.post("/api/conditions")
def save_condition(payload: dict = Body(...)):
    """Add or update your own condition (saved in backend/custom_conditions.json)."""
    try:
        return ne.upsert_condition(payload)
    except (ValueError, TypeError) as e:
        raise HTTPException(400, str(e))


@app.delete("/api/conditions/{key}")
def remove_condition(key: str):
    try:
        ne.delete_condition(key)
    except KeyError:
        raise HTTPException(404, "Only your own conditions can be deleted")
    return {"deleted": key}


@app.get("/api/assess_all")
def assess_all(conditions: str = ""):
    """Every known dish with its overall verdict for the given conditions (Explore page)."""
    cs, rows = _conds(conditions), []
    for d in ne.dish_names():
        r = ne.assess(d, cs, 1.0, with_alternatives=False)
        n = r["nutrition"] or {}
        rows.append({"food": d.title(), "overall": r["overall"], "kcal": n.get("kcal"), "carbs": n.get("carbs"),
                     "protein": n.get("protein"), "fat": n.get("fat")})
    return rows


@app.get("/api/dishes")
def dishes():
    names = set(ne.dish_names())
    if MODEL_PATH.exists():
        try:
            names |= {n.lower() for n in get_model()["names"]}
        except Exception:
            pass
    return sorted(n.title() for n in names)


@app.get("/api/assess")
def assess(food: str, conditions: str = "", servings: float = 1.0):
    return ne.assess(food, _conds(conditions), _servings(servings))


@app.post("/api/predict")
def predict(file: UploadFile = File(...), conditions: str = Form(""), servings: float = Form(1.0)):
    st = get_model()
    import torch
    import torch.nn.functional as F
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Image too large (max 10 MB)")
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        raise HTTPException(400, "That file is not a readable image")
    x = st["tf"](img).unsqueeze(0)
    with torch.no_grad():
        lg = (st["model"](x) + st["model"](torch.flip(x, dims=[3]))) / 2
        p = F.softmax(lg / st["T"], 1)[0]
    top = p.topk(3)
    preds = [{"name": st["names"][i], "prob": round(float(s), 4)} for s, i in zip(top.values, top.indices)]
    return {"predictions": preds, "unsure": preds[0]["prob"] < st["thr"],
            "assessment": ne.assess(preds[0]["name"], _conds(conditions), _servings(servings))}


app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
PAGES = {"home", "scan", "explore", "compare", "history"}


@app.get("/")
def page_conditions():          # page 1: choose your health conditions
    return FileResponse(ROOT / "index.html")


@app.get("/{page}")
def page(page: str):            # home, scan, explore, compare, history
    if page not in PAGES:
        raise HTTPException(404, "Page not found")
    return FileResponse(ROOT / f"{page}.html")
