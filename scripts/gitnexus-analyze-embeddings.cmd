@echo off
set "HF_HOME=D:\AntiGravity\Master-YT-App-main\.tools\huggingface-cache"
set "NODE_OPTIONS=--max-old-space-size=8192"
node D:\AntiGravity\Master-YT-App-main\.tools\gitnexus\node_modules\gitnexus\dist\cli\index.js analyze --skip-agents-md --embeddings --force --verbose
