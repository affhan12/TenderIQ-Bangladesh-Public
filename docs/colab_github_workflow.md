# Notebook workflow: GitHub ⇄ Google Colab ⇄ Mac

GitHub (`affhan12/TenderIQ-Bangladesh`, private, branch `main`) is the **central copy**. Colab and the Mac folder
`~/Desktop/TenderIQ_Bangladesh` both read from and write to GitHub. There is **no automatic synchronisation**: Colab
saves to GitHub when you choose *Save a copy in GitHub*, and the Mac only changes when you run `git pull`.

The working notebook is one file with a fixed name:

```
research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb
```

It is stored **without cell outputs** (small file, readable history). The full run with outputs is kept locally in
`research/notebooks/master_versions/` and `data/raw/`, which are not in Git.

## 1. Open the notebook from GitHub in Colab

1. Open <https://colab.research.google.com> → **File → Open notebook** → **GitHub** tab.
2. Tick **Include private repos**. The first time, a GitHub window asks you to authorise Google Colaboratory — approve it
   on github.com (this is GitHub's own sign-in; no token is typed anywhere).
3. Choose repository `affhan12/TenderIQ-Bangladesh`, branch `main`, and open
   `research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb`.
4. The notebook reads its data from Google Drive (`/content/drive/MyDrive/TenderIQ-BD/...`); run the `drive.mount` cell
   and keep the Drive folder in place. Adjust the paths if your Drive layout differs.

## 2. Save Colab changes back to GitHub

1. **File → Save a copy in GitHub**.
2. Repository `affhan12/TenderIQ-Bangladesh`, branch `main`, file path exactly
   `research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb` (the same file — never a new name).
3. Write a short commit message, e.g. `research: update feature engineering step`.
4. **Untick "Include cell outputs"** so the repository keeps the output-free version.
5. Leave "Include a link to Colaboratory" unticked (it would add a badge cell to the notebook).

Colab creates the commit on GitHub directly. Check it on github.com under *Commits*.

## 3. Pull GitHub changes into the Mac folder

```bash
cd ~/Desktop/TenderIQ_Bangladesh
git status --short          # should show no changes to the notebook
git pull --ff-only          # fast-forward only: stops instead of creating a merge
```

If `git pull --ff-only` stops with "Not possible to fast-forward", do not force anything — see section 5.

## 4. Avoid duplicate notebook files

* Always open the notebook **from GitHub** in Colab, and always save back to the **same path**.
* Do not use *File → Download* and re-add the file; do not keep copies named `(1)`, `(2)`, `(3)`.
* Older versions live in Git history, not in extra files:
  ```bash
  git log --oneline -- research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb
  git show <commit>:research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb > /tmp/old_version.ipynb
  ```
* A "Copy of …" notebook in your Drive (`Colab Notebooks` folder) is only a scratch copy; it is not the project file.

## 5. Avoid merge conflicts (Mac and Colab)

Notebooks are JSON files; Git cannot merge two edited versions safely.

* **Edit in one place at a time.** Finish in Colab and save to GitHub before editing on the Mac, and the other way round.
* **Before editing on the Mac:** `git pull --ff-only`.
* **Before editing in Colab after Mac changes:** on the Mac `git add research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb`,
  `git commit -m "…"`, `git push`; then open the notebook fresh from GitHub in Colab (do not reuse an old tab).
* **Keep outputs cleared** when saving to GitHub; outputs change on every run and cause most conflicts.
* **If a conflict happens anyway:** stop. Do not run `git reset --hard`, `git push --force` or edit the JSON by hand.
  Keep a safe copy (`cp research/notebooks/TenderIQ_Bangladesh_Data_Processing.ipynb ~/Desktop/notebook_backup.ipynb`),
  then decide which version to keep with `git pull --no-rebase` and resolve, or ask for help.

## 6. Authentication and secrets

* Colab ↔ GitHub uses GitHub's OAuth authorisation (step 1.2). It can be revoked at
  GitHub → Settings → Applications → Authorized OAuth Apps.
* The Mac uses your existing Git sign-in (credential helper or SSH key) for `git push`.
* If you ever need to clone the repository *inside* Colab, create a **fine-grained personal access token** limited to
  this repository, store it in **Colab Secrets** (key icon in the left sidebar), and read it with
  `from google.colab import userdata; token = userdata.get("GITHUB_TOKEN")`. Never paste a token, password or API key
  into a notebook cell or commit it.
