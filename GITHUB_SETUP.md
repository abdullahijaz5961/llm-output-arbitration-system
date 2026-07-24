# GitHub setup

## Recommended repository name

`llm-output-arbitration-system`

## Push the repository

```powershell
git init
git branch -M main
git add .
git commit -m "feat: launch LLM output arbitration system"
git remote add origin https://github.com/YOUR_USERNAME/llm-output-arbitration-system.git
git push -u origin main
```

The included workflow runs the automated test suite on pushes and pull requests.

Optional repository secrets:

- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`

The default configuration uses deterministic offline critics and does not require secrets.
