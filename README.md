# NutriScan AI — organized project (14 health conditions)

```
NutriScanAI_Project/
├── README.md
├── notebooks/                      <- Google Colab, run in this order
│   ├── Phase1_Data.ipynb           collect ALL datasets -> manifest.csv (50% of training data by default)
│   ├── Phase2_Train.ipynb          train the food model on the T4 GPU
│   ├── Phase3_Evaluate.ipynb       real test scores, calibration, confidence threshold
│   ├── Phase4_Health_Rules.ipynb   14 disease rule-sets, dish x disease grid, coverage, dietitian review files
│   └── Phase5_Export.ipynb         builds nutriscan_unified.pth for the web app
├── shared/nutriscan_data.py        dataset registry + downloaders
└── webapp/                         <- run on your own computer (a 6-page web app)
    ├── index.html                  Step 1: choose health conditions (list from /api/conditions)
    ├── home.html                   Dashboard: greeting, quick actions, stats donut, recent checks
    ├── scan.html                   Upload / camera / search -> "Can you eat this?" verdict
    ├── explore.html                Browse every dish with your personal verdict (/api/assess_all)
    ├── compare.html                Compare 2-3 foods side by side, with a "best choice"
    ├── history.html                Separate History page (filter, open, delete)
    ├── static/css/style.css        app look: sidebar on desktop, tab bar on phones, light/dark
    ├── static/js/common.js         app shell (sidebar, tabs, theme, pop-up) + shared helpers
    ├── static/js/{profile,home,scan,explore,compare,history}.js   one script per page
    ├── backend/app.py              FastAPI: pages + /api/conditions, /api/assess, /api/assess_all, /api/predict, /api/dishes
    ├── backend/nutrition_engine.py rules for 14 conditions + 133 dishes (+ optional extra_nutrition.csv, verdict_overrides.csv)
    ├── models/                     <- PUT nutriscan_unified.pth HERE
    └── requirements.txt
```

## Conditions
Diabetes · High blood pressure · Heart/cholesterol · Obesity/weight loss · Kidney · Fatty liver · PCOS/PCOD · Thyroid ·
Gout/uric acid · Acidity/GERD · Celiac/gluten · Lactose intolerance · Anemia · General healthy eating.

## Run order
1. Phase 1 → 2 → 3 → 4 → 5 (one notebook at a time; Phases 2, 3, 5 need the T4 GPU).
2. Download `nutriscan_unified.pth` from Phase 5 into `webapp/models/`.
3. Web app:
```
cd webapp
pip install -r requirements.txt
uvicorn backend.app:app --port 8000      # open http://localhost:8000
```
Open `/` → pick conditions → Continue → Scan. Use the sidebar (desktop) or bottom tabs (phone) for Home, Explore, Compare, History.

## Adding / editing conditions (no code needed)
On the **My conditions** page click **＋ Add your own condition**: give it a name, set per-serving limits (calories, carbs, sugar, fat, sodium, protein)
and tap food types to *limit* or *avoid* (sweets, fried, gluten, spicy, high purine, …). Your conditions are saved in
`webapp/backend/custom_conditions.json`, marked with Custom badge, and can be edited or deleted with the pencil and bin icons. The 14 built-in conditions are fixed in `nutrition_engine.py`.
To use your custom conditions in Phase 4, copy `custom_conditions.json` to `MyDrive/NutriScanAI/health/`.

## Improving the disease part
* `backend/extra_nutrition.csv`: better nutrition numbers (IFCT 2017). Columns: name,kcal,protein,carbs,fat,sodium,fiber,sugar,gi,tags
* `backend/verdict_overrides.csv`: dietitian corrections. Columns: food,condition,verdict,note (verdict = PROCEED/CAUTION/BAD).

## Honest notes
* Phase 1 uses `DATA_FRACTION = 0.5` (half the training images; val/test stay complete).
* Scores depend on your run; Phase 3 reports the true numbers.
* Verdicts are rule-based and approximate — **not medical advice**.
