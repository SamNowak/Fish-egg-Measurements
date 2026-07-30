## What you need before you start

- A **Windows computer** (these instructions use Windows).
- The project folder. On the original computer it lives here:
  `...\Desktop\egg_measurments`
  (If you are on a different computer, it may be somewhere else — just note the full path to
  the folder, you will need it.)
- Your **new images**, which must be **`.czi`** microscope files from the **same microscope
  setup** as the existing ones. Ordinary photos (`.jpg`, `.png`) or phone pictures will
  **not** work — the program needs the microscope's `.czi` files because they contain the
  hidden scale information that lets it convert pixels into millimetres.

---

# PART 1 — One-Time Setup per computer

### Step 1.1 — Open the Anaconda Prompt (or check if you already have it)

Click the Windows **Start** menu and type **`Anaconda Prompt`**.

- **If it appears:** click it to open it. A black text window opens. Miniconda is already
  installed — skip to **Step 1.3**.
- **If it does NOT appear:** you need to install Miniconda — continue to **Step 1.2**.

### Step 1.2 — Install Miniconda (only if you don't already have it)

1. Go to **https://www.anaconda.com/download** in your web browser.
2. Find the **Miniconda** section and download the **Windows 64-bit graphical installer**
   (it is a file ending in `.exe`).
3. Double-click the downloaded file to start the installer.
4. Click through the steps. When asked **"Install for:"**, choose **"Just Me"** (this avoids
   needing administrator permission). Otherwise, accept the default options on every screen.
5. When it finishes, click **Finish**.
6. Open the **Anaconda Prompt** from the Start menu (as in Step 1.1). You should now have it.

> Tip: install into a folder with no spaces in the name (the default location is fine).

### Step 1.3 — Create the environment and install the libraries

In the Anaconda Prompt window, type each line below and press **Enter** after each one. Wait
for one to finish before typing the next. (You can copy a line, then right-click inside the
black window to paste it.)

First, go to the project folder. **Replace the path** with your actual folder location if it
is different:

```
cd C:\Users\nowak\Desktop\egg_measurments
```

Now create the environment (this makes a clean, separate workspace named `fish_eggs`):

```
conda create -n fish_eggs python=3.13 -y
```

Turn the environment on:

```
conda activate fish_eggs
```

You should now see `(fish_eggs)` at the start of the line. Now install the libraries the
program needs. This reads the exact, tested list from the project's `requirements.txt`:

```
pip install -r requirements.txt
```

This step downloads several packages and can take a few minutes. Let it finish.

### Step 1.4 — Check that it worked

Run the built-in tests:

```
python -m pytest tests/ -q
```

If you see a line of dots and a message ending in **`passed`**, everything is installed
correctly. Setup is complete — you never have to do Part 1 again on this computer.

---

# PART 2 — Measuring New Images (the part you do every time)

### Step 2.1 — Name your new image files correctly  ⚠️ (most important step)

The program only recognises files that follow this exact naming pattern:

```
FishID<number>_Samp<number>Size.czi
```

**Good examples** (these will work):

```
FishID812_Samp1Size.czi
FishID812_Samp2Size.czi
FishID47_Samp3Size.czi
```

- `FishID812` = the ID number of the fish.
- `Samp1` = which sample/subsample this is (usually 1, 2, or 3).
- `Size` and `.czi` must be there exactly as shown.

**Bad examples** (these will be silently skipped and NOT measured):

```
egg photo 1.czi          ← doesn't start with FishID
Fish812_Sample1.czi      ← missing "ID", "Samp", and "Size"
FishID812_Samp1Size.jpg  ← not a .czi microscope file
```

Two extra rules:
- If a file name contains the word **`Blank`** (for example `FishID812_Samp1Size_Blank.czi`),
  the program treats it as a control image and **skips** it on purpose.
- A new fish must use an **ID number that isn't already in the folder**, unless you are adding
  a new *sample* of an existing fish — in which case just use the next `Samp` number.

### Step 2.2 — Put your new images in the image folder

Open **File Explorer** and go to the project folder, then into the folder named:

```
AEL Fecundity
```

(Full path on the original computer:
`C:\Users\nowak\Desktop\egg_measurments\AEL Fecundity`)

This folder already contains all the images that have been measured before. **Copy your new
`.czi` files into this same folder**, alongside the existing ones. You do not delete or move
anything — you are just adding to the pile.

### Step 2.3 — Open the Anaconda Prompt and go to the project folder

Open the **Anaconda Prompt** (Start menu → type `Anaconda Prompt`). Then type:

```
cd C:\Users\nowak\Desktop\egg_measurments
```

(Replace the path if your folder is elsewhere.)

### Step 2.4 — Turn on the environment

```
conda activate fish_eggs
```

You should see `(fish_eggs)` appear at the start of the line. This means the toolbox is
loaded.

### Step 2.5 — Run the program

```
python scripts\run_pipeline.py
```

The program will start working through every image in the `AEL Fecundity` folder. You will
see a line appear for each image as it goes. With a few hundred images this takes a few
minutes; please be patient and let it finish.

When it is done, the last two lines tell you the run's ID and where the spreadsheet was
saved, for example:

```
run_id=20260630_142530
xlsx=...\output\measurements_20260630_142530.xlsx
```

> **Want a quick test first?** To check things work on just a handful of images before doing
> the whole folder, run this instead — it only processes the first 12 images:
> ```
> python scripts\run_pipeline.py --limit 12
> ```

### Step 2.6 — Find your results

Open **File Explorer** and go into the **`output`** folder inside the project. Your new
results are the files with the **most recent date and time** in their name (matching the
`run_id` printed at the end of the run):

- `measurements_<date_time>.xlsx` — the spreadsheet with all the measurements.
- `overlays\` (folder) — a labelled picture for each image, so you can check the eggs were
  found correctly.

Older result files from previous runs are left untouched, so you always have a history.

---

# PART 3 — Reading the Results Spreadsheet

Open the newest **`measurements_<date_time>.xlsx`** in Excel. It has **three tabs** at the
bottom:

### Tab 1: `per_photo_diameters` — start here (easiest to read)
One row per image. The useful columns:
- **`auto_mean_mm`** — the **average egg diameter** (in millimetres)
- **`egg_01_mm`, `egg_02_mm`, …** — each individual egg's diameter, ordered left to right.
- **`n_eggs`** — how many eggs were found and measured in that image.

These numbers use the main diameter definition (`axis_major_length` — the longest diameter
across each egg).

### Tab 2: `per_egg` — full detail, one row per egg
Every egg gets its own row, with the fish ID, sample number, and **all four** diameter
versions. The main one is the column **`axis_major_length_mm`**. (The others —
`feret_diameter_max_mm`, `axis_minor_length_mm`, `equivalent_diameter_area_mm` — are there in
case they are needed, but `axis_major_length_mm` is the validated one.)

### Tab 3: `per_image_summary` — counts and averages per image
The number of eggs found, the average and middle (median) diameter, and how many objects were
filtered out (border/size/shape). Useful for spotting unusual images.

> **A note on egg counts:** the program **leaves out any egg that touches the edge** of the
> image (because a cut-off egg can't be measured properly) and filters out non-egg debris. So
> some images will show **8 or 9 eggs instead of 10**. This is normal and expected, and it
> does not harm the average.

---

# PART 4 — If Something Goes Wrong

**The window says `found 0 CZI files`.**
You are probably not in the right folder, or the images aren't in the `AEL Fecundity` folder.
Re-check Step 2.3 (the `cd` line) and Step 2.2 (where the images go).

**My new image isn't in the results / it was "skipped."**
Almost always a naming problem. Re-read Step 2.1. The name must look exactly like
`FishID<number>_Samp<number>Size.czi`, and the file must really be a `.czi`. Also check the
name doesn't contain the word `Blank` (those are skipped on purpose).

**It says `no images produced measurements; aborting`.**
None of the files could be measured — usually every file had a wrong name or wasn't a real
`.czi`. Fix the names (Step 2.1) and try again.

**I see a `calibration ... deviates` warning.**
The program reads the scale from each image's hidden microscope data. This warning means a
new image's scale is different from the usual setup. It will still run using that image's own
scale, but it's worth checking the new images came from the **same microscope settings** as
the originals, otherwise the measurements may not be comparable.

**`conda` is not recognized / the commands don't work.**
You are probably in the plain Windows Command Prompt instead of the **Anaconda Prompt**. Close
it and open **Anaconda Prompt** from the Start menu (Step 1.1).

**`ModuleNotFoundError` (a library is missing).**
The environment isn't turned on, or wasn't set up. Make sure you ran `conda activate fish_eggs`
(Step 2.4) and that you see `(fish_eggs)` at the start of the line. If it still fails, redo
Step 1.3.

---

# Quick Reference Card (for someone who's done it before)

```
:: 1. Put new FishID..._Samp...Size.czi files into the "AEL Fecundity" folder

:: 2. Open Anaconda Prompt, then:
cd C:\Users\nowak\Desktop\egg_measurments
conda activate fish_eggs
python scripts\run_pipeline.py

:: 3. Open the newest file in the "output" folder:
::    output\measurements_<date_time>.xlsx   ->  tab "per_photo_diameters"
```

---

### Notes for whoever maintains this code (not needed for normal use)
- Measurements are **diameter**, not circumference. The headline metric is
  `axis_major_length` (set in `egg_pipeline/config.py` as `display_diameter`). Adding a true
  circumference/perimeter column means adding `perimeter`/`perimeter_crofton` to
  `config.diameter_props` and re-validating.
- `scripts/run_pipeline.py` measures images only and needs **no** manual datasheet.
  `scripts/run_validation.py` and `scripts/export_egg_diameters.py` compare against the manual
  `sauger_fecundity_datasheet.csv` and are only relevant for eggs that were **also** measured
  by hand — they are not part of measuring brand-new fish.
- Every run writes a new timestamped workbook plus a log in `output/logs/`. Originals in
  `AEL Fecundity/` are never modified.
