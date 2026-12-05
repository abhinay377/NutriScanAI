"""NutriScan AI - dataset registry, downloaders and manifest builder.

Used by  Phase 1 (build manifest)  and  Phase 2 (re-download data in a fresh Colab session).
Every dataset is turned into the same thing: image files in  <class folder>/  ->  one manifest.csv
with columns  path,label,source,split.
"""
import os, re, json, glob, zipfile, hashlib, random, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import pandas as pd

LOCAL = "/content/datasets"          # fast local copies (re-created automatically if the runtime resets)
FOOD101_ROOT = "/content/data"
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
SPLIT_NAMES = {"train", "val", "valid", "validation", "test", "images", "image", "data", "dataset"}

# ------------------------------------------------------------------ class names
CANON = {  # many spellings -> ONE class (lower case on both sides)
    "chana masala": "chole", "chhole": "chole", "golgappa": "pani puri", "puchka": "pani puri",
    "phuchka": "pani puri", "chapati": "roti", "phulka": "roti", "daal": "dal", "dal fry": "dal",
    "chicken biryani": "biryani", "mutton biryani": "biryani", "fish biryani": "biryani",
    "hyderabadi biryani": "biryani", "pakoda": "pakora", "pakoras": "pakora", "bhajia": "pakora",
    "momo": "momos", "ladoo": "laddu", "burfi": "barfi", "ras malai": "rasmalai",
    "vada paav": "vada pav", "tea": "masala chai", "chai": "masala chai", "daal makhani": "dal makhani",
    "daal tadka": "dal tadka", "kachori": "kachori", "kachodi": "kachori", "pav bhaji masala": "pav bhaji",
    "gajar halwa": "gajar ka halwa", "chicken tikka masala": "chicken tikka masala",
    "butter naan": "naan", "garlic naan": "naan", "chole bhature": "chole bhature",
}


def canon(name):
    n = re.sub(r"\s+", " ", re.sub(r"[_\-]+", " ", str(name))).strip().lower()
    return CANON.get(n, n).title()


# ------------------------------------------------------------------ registry
REGISTRY = {
    "food101": dict(kind="food101", desc="Food-101: 101 classes, 101k images, official train/test split"),
    "food121_indian": dict(kind="hf_food121", repo="ItsNotRohit/Food121-224",
                           desc="Indian classes of Food121-224 (HF); it already merges the two Kaggle sets below"),
    "khana": dict(kind="folder", path="/content/drive/MyDrive/Khana",
                  desc="Khana: 131k images, 80 Indian dishes (github.com/prabhuomkar/Khana, copy to Drive)"),
    "kaggle_indian80": dict(kind="kaggle", slug="iamsouravbanerjee/indian-food-images-dataset",
                            desc="Kaggle Indian Food Images: ~4000 images, 80 classes (mostly sweets/mains)"),
    "kaggle_indian20": dict(kind="kaggle", slug="l33tc0d3r/indian-food-classification",
                            desc="Kaggle Indian Food Classification, 20 classes (ALREADY inside Food121 - keep off)"),
    "kaggle_massive": dict(kind="kaggle", slug="anshulmehtakaggl/themassiveindianfooddataset",
                           desc="Kaggle Massive Indian Food (ALREADY inside Food121 - keep off)"),
    "hf_indian25": dict(kind="hf_repo", repo="SKSKCulinaryAI/Indian_Food_Images_Dataset",
                        desc="HF Indian Food Images: 25 classes, 128px images (low resolution)"),
    "custom_street": dict(kind="folder", path="/content/drive/MyDrive/NutriScanAI/custom_street_food",
                          desc="YOUR OWN street-food photos: one sub-folder per dish (pani_puri/, vada_pav/, ...)"),
}


def _folder_of(name):
    return os.path.join(LOCAL, name)


# ------------------------------------------------------------------ downloaders
def setup_kaggle():
    """Use Colab secrets KAGGLE_USERNAME / KAGGLE_KEY, or a kaggle.json in /content."""
    try:
        from google.colab import userdata
        os.environ["KAGGLE_USERNAME"] = userdata.get("KAGGLE_USERNAME")
        os.environ["KAGGLE_KEY"] = userdata.get("KAGGLE_KEY")
        return True
    except Exception:
        pass
    if os.path.exists("/content/kaggle.json"):
        os.makedirs(os.path.expanduser("~/.kaggle"), exist_ok=True)
        subprocess.run("cp /content/kaggle.json ~/.kaggle/ && chmod 600 ~/.kaggle/kaggle.json", shell=True)
        return True
    return "KAGGLE_KEY" in os.environ


def _download_kaggle(name, slug):
    out = _folder_of(name)
    if os.path.isdir(out) and glob.glob(out + "/**/*.*", recursive=True):
        return out
    if not setup_kaggle():
        raise RuntimeError("Kaggle credentials missing: add Colab secrets KAGGLE_USERNAME and KAGGLE_KEY "
                           "(Kaggle > Settings > Create New Token), or upload kaggle.json to /content.")
    os.makedirs(out, exist_ok=True)
    subprocess.run(["kaggle", "datasets", "download", "-d", slug, "-p", out, "--unzip"], check=True)
    return out


def _download_hf_repo(name, repo):
    out = _folder_of(name)
    if os.path.isdir(out) and glob.glob(out + "/**/*.*", recursive=True):
        return out
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id=repo, repo_type="dataset", local_dir=out)
    return out


def _download_food121_indian(name, repo, exclude):
    """Save only the classes that are NOT Food-101 classes as image files."""
    out = _folder_of(name)
    if os.path.isdir(out) and glob.glob(out + "/**/*.jpg", recursive=True):
        return out
    from datasets import load_dataset
    ds = load_dataset(repo)
    names = ds[list(ds.keys())[0]].features["label"].names
    keep = {i for i, n in enumerate(names) if canon(n) not in exclude}
    print(f"  Food121: {len(keep)} Indian/extra classes ->", sorted(canon(names[i]) for i in keep))
    k = 0
    for split in ds.keys():
        sub = ds[split].filter(lambda l: l in keep, input_columns="label")   # does not decode images
        for ex in sub:
            d = os.path.join(out, canon(names[ex["label"]]).replace(" ", "_"))
            os.makedirs(d, exist_ok=True)
            ex["image"].convert("RGB").save(os.path.join(d, f"{split}_{k}.jpg"), quality=92); k += 1
    return out


def _unzip_all(root):
    """Extract any zip files found; return every folder that may hold images."""
    roots = [root]
    for z in glob.glob(os.path.join(root, "**", "*.zip"), recursive=True):
        dest = os.path.join(LOCAL, "_unzipped_" + os.path.splitext(os.path.basename(z))[0])
        if not os.path.exists(dest):
            print("  extracting", z); zipfile.ZipFile(z).extractall(dest)
        roots.append(dest)
    return roots


def prepare(name, food101_names=None):
    """Make sure dataset `name` exists locally; return its root folder (or None for Food-101)."""
    r = REGISTRY[name]
    k = r["kind"]
    if k == "food101":
        return None
    if k == "kaggle":
        return _download_kaggle(name, r["slug"])
    if k == "hf_repo":
        return _download_hf_repo(name, r["repo"])
    if k == "hf_food121":
        return _download_food121_indian(name, r["repo"], food101_names or set())
    if k == "folder":
        if not os.path.isdir(r["path"]):
            raise FileNotFoundError(f"{r['path']} not found - mount Drive and copy the dataset there")
        return _unzip_all(r["path"])
    raise ValueError(k)


# ------------------------------------------------------------------ scan folders
def scan_folder(roots, min_images=20):
    """Class = name of the folder that directly holds the images (train/val/test folders ignored)."""
    roots = [roots] if isinstance(roots, str) else roots
    by_class = {}
    for root in roots:
        for dp, _, files in os.walk(root):
            cls = os.path.basename(dp)
            if cls.lower() in SPLIT_NAMES:
                continue
            imgs = [os.path.join(dp, f) for f in files if os.path.splitext(f)[1].lower() in IMG_EXT]
            if imgs:
                by_class.setdefault(canon(cls), []).extend(imgs)
    return {k: v for k, v in by_class.items() if len(v) >= min_images}


def _md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ------------------------------------------------------------------ manifest
def build_manifest(enabled, max_per_class=600, food_train_fraction=1.0, seed=42, data_fraction=1.0):
    """Return (manifest DataFrame, report dict). Food-101 keeps its OFFICIAL test split.
    data_fraction: share of the TRAIN images kept per class (0.5 = half). val/test stay complete."""
    rows, report = [], {}
    f_names = set()
    if "food101" in enabled:
        from torchvision import datasets
        tr = datasets.Food101(FOOD101_ROOT, split="train", download=True)
        te = datasets.Food101(FOOD101_ROOT, split="test", download=True)
        cn = [canon(c) for c in tr.classes]
        f_names = set(cn)
        perm = np.random.RandomState(seed).permutation(len(tr._image_files))
        n_val = int(0.1 * len(perm)); val_ix, tr_ix = set(perm[:n_val].tolist()), perm[n_val:]
        tr_ix = set(tr_ix[: int(food_train_fraction * len(tr_ix))].tolist())
        for i, (p, l) in enumerate(zip(tr._image_files, tr._labels)):
            if i in val_ix: rows.append((str(p), cn[l], "food101", "val"))
            elif i in tr_ix: rows.append((str(p), cn[l], "food101", "train"))
        rows += [(str(p), cn[l], "food101", "test") for p, l in zip(te._image_files, te._labels)]
        report["food101"] = {"classes": len(cn), "images": sum(r[2] == "food101" for r in rows)}

    rng = random.Random(seed)
    extra = []
    for name in enabled:
        if name == "food101":
            continue
        try:
            root = prepare(name, f_names)
            by_class = scan_folder(root)
        except Exception as e:
            print(f"[skip] {name}: {str(e)[:150]}"); report[name] = {"error": str(e)[:150]}; continue
        n_img = 0
        for cls, paths in by_class.items():
            paths = sorted(paths); rng.shuffle(paths)
            for p in paths[:max_per_class]:
                extra.append((p, cls, name)); n_img += 1
        report[name] = {"classes": len(by_class), "images": n_img}
        print(f"[ok] {name}: {len(by_class)} classes, {n_img} images")

    # exact-duplicate removal across ALL sources (avoids train/test leakage between datasets)
    seen, uniq = {}, []
    all_paths = [r[0] for r in rows] + [e[0] for e in extra]
    with ThreadPoolExecutor(8) as ex:
        hashes = list(ex.map(_md5, all_paths))
    h_food, h_extra = hashes[:len(rows)], hashes[len(rows):]
    for h in h_food: seen[h] = True
    dup = 0
    for e, h in zip(extra, h_extra):
        if h in seen: dup += 1; continue
        seen[h] = True; uniq.append(e)
    report["duplicates_removed"] = dup

    # 80/10/10 split per class for the non-Food-101 sources
    by_cls = {}
    for p, cls, src in uniq: by_cls.setdefault((cls, src), []).append((p, cls, src))
    for items in by_cls.values():
        rng.shuffle(items); n = len(items); a, b = int(.8 * n), int(.9 * n)
        for j, (p, cls, src) in enumerate(items):
            rows.append((p, cls, src, "train" if j < a else "val" if j < b else "test"))

    df = pd.DataFrame(rows, columns=["path", "label", "source", "split"])
    if data_fraction < 1.0:      # keep a seeded, per-class share of the training images
        tr = df[df.split == "train"].groupby(["label", "source"], group_keys=False).apply(
            lambda g: g.sample(max(1, int(round(len(g) * data_fraction))), random_state=seed))
        df = pd.concat([tr, df[df.split != "train"]]).sort_index().reset_index(drop=True)
        report["data_fraction"] = data_fraction
    return df, report


def ensure_data(df):
    """Phase 2 helper: re-create local files for every source in the manifest if they vanished."""
    f_names = set(df[df.source == "food101"].label)
    for src in df.source.unique():
        sample = df[df.source == src].path.iloc[0]
        if not os.path.exists(sample):
            print("re-downloading", src); prepare(src, f_names)
    if "food101" in set(df.source) and not os.path.exists(df[df.source == "food101"].path.iloc[0]):
        from torchvision import datasets
        datasets.Food101(FOOD101_ROOT, split="train", download=True)
        datasets.Food101(FOOD101_ROOT, split="test", download=True)
    missing = (~df.path.map(os.path.exists)).sum()
    print("missing files after ensure_data:", int(missing))
