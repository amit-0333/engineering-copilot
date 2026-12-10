$out = "space_build"
if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory $out | Out-Null
Copy-Item Dockerfile, start.sh, requirements.txt, .dockerignore, .gitattributes -Destination $out
Copy-Item src, ui -Recurse -Destination $out
New-Item -ItemType Directory "$out\deploy" | Out-Null
Copy-Item deploy\chroma_db -Recurse -Destination "$out\deploy\chroma_db"
Get-ChildItem $out -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
@"
---
title: Engineering Knowledge Copilot
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

RAG chatbot over the FastAPI docs and answered GitHub Discussions, with source citations.
"@ | Set-Content "$out\README.md" -Encoding ascii
Write-Host "Built $out"