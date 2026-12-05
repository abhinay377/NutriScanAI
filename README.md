# NutriScan AI
 
Condition-aware food recognition for Indian and global dishes. Upload a photo or search a dish, and get a clear **PROCEED**, **CAUTION** or **BAD** verdict for 14 health conditions, with nutrition values, reasons and healthier alternatives.
 
> **Disclaimer:** All verdicts are approximate, general guidance. They are not medical advice and do not replace the plan given by a doctor or dietitian.
 
## Features
 
- Recognises Indian dishes and street food as well as common global dishes (image model trained in Google Colab on a T4 GPU).
- Verdicts for 14 conditions: diabetes, high blood pressure, heart and cholesterol, obesity and weight loss, kidney disease, fatty liver, PCOS and PCOD, thyroid, gout, acidity and GERD, celiac (gluten), lactose intolerance, anemia, and general healthy eating.
- Portion-aware: values scale with the portion, so two idlis can pass for diabetes while three do not.
- Better picks: up to three safer dishes when a food is not PROCEED.
- Add, edit and delete your own conditions from the web page, with no code.
- Six-page web app: conditions, home dashboard, scan, explore, compare and history. Light and dark themes, responsive layout.
- Expert-in-the-loop: nutrition values and dietitian corrections can be supplied as CSV files.
 
## Screenshots
 
| Home | Scan | Mobile |
|---|---|---|
| ![Home dashboard](docs/images/home.png) | ![Scan result](docs/images/scan.png) | ![Mobile view](docs/images/mobile.png) |
 
## How it works
 
```mermaid
flowchart LR
  subgraph Colab["Training in Google Colab"]
    D["Datasets"] --> P["Phases 1 to 5 (T4 GPU)"] --> DR[("Google Drive")]
  end
  P --> M["nutriscan_unified.pth"]
  subgraph Local["Web app on your computer"]
    B["Browser, 6 pages"] <--> S["FastAPI backend"] --> E["Nutrition engine"]
  end
  M --> S
```
 
### Verdict logic
 
```mermaid
flowchart TD
  A["Dish, conditions and portion"] --> B["Find the dish in the nutrition table"]
  B -->|no match| N["CAUTION: cannot judge yet"]
  B --> C["Scale by portion"]
  C --> D["Run rules for each selected condition"]
  O["verdict_overrides.csv"] --> D
  D --> P["PROCEED"]
  D --> W["CAUTION"]
  D --> X["BAD"]
  P --> F["Overall verdict = worst result"]
  W --> F
  X --> F
  F --> G["Better picks if not PROCEED"]
```
 
### Photo scan
 
```mermaid
sequenceDiagram
  participant Br as Browser
  participant Api as FastAPI backend
  participant M as Image model
  participant E as Nutrition engine
  Br->>Api: POST /api/predict (photo, conditions, portion)
  Api->>M: preprocess and predict
  M-->>Api: top 3 dishes
  Api->>E: assess top dish
  E-->>Api: verdicts, nutrition, swaps
  Api-->>Br: predictions, unsure flag, verdict
```
 
## Datasets
 
| Dataset | Content | Loaded by |
|---|---|---|
| Food-101 | 101 classes, about 101,000 images, official test split | torchvision (automatic) |
| Food121-224 (Indian classes) | About 20 extra Indian classes | Hugging Face (automatic) |
| Khana | About 131,000 images, 80 Indian dishes | Copy to Google Drive |
| Kaggle Indian Food Images | About 4,000 images, 80 classes | Kaggle API |
| Hugging Face Indian Food Images | 25 classes, low resolution | Automatic (off by default) |
| Your own street-food photos | One folder per dish | Google Drive folder |
 
Class names are merged across datasets, exact duplicate images are removed with an MD5 hash so test images never leak into training, and `DATA_FRACTION` (default 0.5) controls how much of the training data is used. Validation and test sets stay complete.
 
## Training pipeline
 
Run the notebooks one at a time, in order. Everything is saved to Google Drive, so each phase resumes where the last one stopped.
 
| Phase | Notebook | GPU | Produces |
|---|---|---|---|
| 1 Data | `Phase1_Data.ipynb` | No | `manifest.csv`, `classes.json` |
| 2 Train | `Phase2_Train.ipynb` | T4 | Best EMA checkpoint (EfficientNet-V2-S by default) |
| 3 Evaluate | `Phase3_Evaluate.ipynb` | T4 | Test scores, calibration temperature, confidence threshold |
| 4 Health rules | `Phase4_Health_Rules.ipynb` | No | Coverage report, dietitian review files |
| 5 Export | `Phase5_Export.ipynb` | T4 | `nutriscan_unified.pth` for the web app |
 
Training uses a pretrained backbone with AdamW, warm-up and cosine decay, label smoothing, MixUp and CutMix, TrivialAugment, EMA weights, class-balanced sampling, mixed precision and test-time augmentation. Phase 3 calibrates confidence with temperature scaling and picks a threshold below which the app asks the user to choose the dish.
 
## Project structure
 
```
.
├── notebooks/            Phase1_Data ... Phase5_Export (Google Colab)
├── shared/
│   └── nutriscan_data.py dataset registry, downloaders, manifest builder
├── webapp/
│   ├── index.html  home.html  scan.html  explore.html  compare.html  history.html
│   ├── static/css/style.css
│   ├── static/js/        common, profile, home, scan, explore, compare, history
│   ├── backend/
│   │   ├── app.py                 FastAPI app and API
│   │   └── nutrition_engine.py    nutrition table, tags, rules, swaps
│   ├── models/                    put nutriscan_unified.pth here
│   └── requirements.txt
├── docs/images/          screenshots used in this README
└── README.md
```
 
## Quick start
 
### 1. Train in Google Colab
 
1. Open [Google Colab](https://colab.research.google.com) and choose **File, then Upload notebook**. Upload one `.ipynb` file at a time.
2. Run `Phase1_Data` on a CPU runtime. For Khana and Kaggle data, copy Khana to Drive and add `KAGGLE_USERNAME` and `KAGGLE_KEY` as Colab secrets.
3. Run `Phase2_Train` with **Runtime, Change runtime type, T4 GPU**. Try `efficientnet_b0` with 3 epochs first, then the full configuration.
4. Run Phase 3, Phase 4 and Phase 5. Download `nutriscan_unified.pth`.
 
### 2. Run the web app
 
```bash
git clone https://github.com/abhinay377/NutriScan-AI.git
cd NutriScan-AI/webapp
pip install -r requirements.txt
# put nutriscan_unified.pth in webapp/models/
uvicorn backend.app:app --port 8000
```
 
Open <http://localhost:8000>, choose your conditions, then continue to **Scan**. Without the model file the app still works for searching dishes by name.
 
## Customisation
 
| What | How |
|---|---|
| Add your own condition | Use **Add your own condition** on the first page. It is saved to `webapp/backend/custom_conditions.json` |
| Better nutrition numbers | Add `webapp/backend/extra_nutrition.csv` with columns `name,kcal,protein,carbs,fat,sodium,fiber,sugar,gi,tags` (see Indian Food Composition Tables, IFCT 2017) |
| Dietitian corrections | Add `webapp/backend/verdict_overrides.csv` with columns `food,condition,verdict,note` (verdict is PROCEED, CAUTION or BAD) |
 
## API
 
| Method and path | Purpose |
|---|---|
| `GET /api/health` | Model file present, condition list |
| `GET /api/conditions` | All conditions with description and limits |
| `POST /api/conditions` | Add or update a custom condition |
| `DELETE /api/conditions/{key}` | Delete a custom condition |
| `GET /api/condition-options` | Food types and limit fields for the editor |
| `GET /api/dishes` | Dish names for search suggestions |
| `GET /api/assess` | Verdict for a dish (`food`, `conditions`, `servings`) |
| `GET /api/assess_all` | Overall verdict for every dish |
| `POST /api/predict` | Photo upload (up to 10 MB), top 3 dishes and verdict |
 
## Status and limitations
 
- The nutrition engine, dataset merging, backend API and all six pages have been tested. The model training run, its accuracy and the photo scan with a trained model file still need to be run on a Colab T4 GPU.
- Gluten, dairy, purine and spice flags are inferred from dish names and will be wrong for some dishes. Use the overrides file to correct them.
- Nutrition values are approximate per typical serving. One dish per photo is recognised, and portion size is chosen by the user.
- The condition editor changes a saved file, so it is meant for local use and needs authentication before it is put online.
 
## Roadmap
 
- Multi-food detection and portion estimation from the image.
- Complete Indian Food Composition Tables values.
- A trainable suitability model once dietitian-labelled data exists.
- User accounts, server-side history and regional languages.
 
## License
 
Released under the MIT License. See `LICENSE`.
 
## Author
 
Bitla Abhinay. GitHub: [abhinay377](https://github.com/abhinay377).
 
