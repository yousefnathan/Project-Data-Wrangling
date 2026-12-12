# Git & Authentic Contribution Guide (Project 25)

## 1. Current Repository Status
- **Finding**: Neither `D:\Youhanna\DW_Project_Complete\DW Implementation\Data Wrangling` nor its parent directories contain a `.git` repository (`git status` returns `fatal: not a git repository`).
- **Policy**: Do **not** manufacture, backdate, or spoof commits for the 6 team members. Existing work completed without Git cannot be reconstructed as genuine historical commits.

---

## 2. Recommended Authentic Workflow (Branch → Commit → PR → Merge)

Before initializing or pushing, confirm the target GitHub/GitLab repository ownership and remote URL with your team.

1. **Initialize & Set Baseline (Project Lead / Member 6)**:
   ```bash
   git init -b main
   git add .
   git commit -m "chore: initial baseline Project 25 pipeline"
   git remote add origin <TEAM_REPOSITORY_URL>
   git push -u origin main
   ```
2. **Per-Member Feature Branches (Members 1–6)**:
   Each teammate configures their real Git identity locally and works on their own branch:
   ```bash
   git config user.name "<Real Student Name>"
   git config user.email "<real.university@email>"
   git checkout -b feat/member-<N>-<topic>
   ```
3. **Commit & Open Pull Request**:
   Each member commits their own changes/review updates and pushes their branch:
   ```bash
   git add <owned_files>
   git commit -m "feat(member-<N>): <concise description of verified work>"
   git push -u origin feat/member-<N>-<topic>
   ```
   Open a Pull Request on the hosting platform, have a teammate review, and merge into `main`.

---

## 3. Verifying Real Author Attribution (`git log`)

At the oral defense, verify authentic per-member contributions with:

```bash
# Summary of commits per author
git shortlog -sn --all

# Detailed commit history with author, email, and UTC date
git log --pretty=format:"%h | %an <%ae> | %ad | %s" --date=iso-strict -n 30

# Files touched by a specific author
git log --author="<Real Student Name>" --stat
```
