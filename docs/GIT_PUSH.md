# Pushing to GitHub

Create an empty repository named `personal_expense_tracker_project` on github.com (no README), then, inside this folder:

```bash
git init
git add .
git commit -m "Add student expense tracker: data pipeline, Oracle SQL/PL-SQL, tests, report"
git branch -M main
git remote add origin https://github.com/<your-username>/personal_expense_tracker_project.git
git push -u origin main
```
If the repository already has files: `git pull origin main --allow-unrelated-histories` first, resolve conflicts, then push.

Add the Power BI file and your demo-video link afterwards:
```bash
git add powerbi/CampusPurse_Dashboard.pbix README.md
git commit -m "Add Power BI dashboard and demo link"
git push
```
Keep commits honest: commit as you finish real pieces of work; do not rewrite dates or history.
