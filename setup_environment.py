import os
import sys
import subprocess

def run_command(command, shell=False):
    """Utility to run system commands and stream output."""
    process = subprocess.Popen(
        command, 
        stdout=subprocess.PIPE, 
        stderr=subprocess.STDOUT, 
        text=True, 
        shell=shell, 
        encoding="utf-8", 
        errors="ignore"
    )
    while True:
        output = process.stdout.readline()
        if output == '' and process.poll() is not None:
            break
        if output:
            print(output.strip())
    rc = process.poll()
    return rc

print("==========================================================")
print("  Starting Star Schema Offline SQL RAG Environment Setup")
print("==========================================================\n")

# 1. Verify Python Version
print(f"[✓] Found Python Version: {sys.version.split()[0]}")

# 2. Check Ollama and Pull Qwen 2.5 Coder 7B
print("\n[*] Checking local Ollama instance...")
try:
    # Check if ollama CLI is available
    subprocess.run(["ollama", "--version"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print("[✓] Ollama CLI found! Pulling Qwen 2.5 Coder 7B (Optimized for SQL)...")
    # Pull the coder model
    rc = run_command(["ollama", "pull", "qwen2.5-coder:7b"])
    if rc != 0:
        print("[!] Ollama pull returned a non-zero exit code. Please make sure Ollama is open and running in your taskbar.")
except (subprocess.CalledProcessError, FileNotFoundError):
    print("[!] Ollama is not installed or not in your system PATH.")
    print("    Please download and run Ollama from https://ollama.com before continuing.")

# 3. Create Python Virtual Environment (env)
print("\n[*] Creating isolated virtual environment (env)...")
venv_dir = os.path.join(os.getcwd(), "env")
if not os.path.exists(venv_dir):
    rc = run_command([sys.executable, "-m", "venv", "env"])
    if rc == 0:
        print("[✓] Virtual environment created successfully.")
    else:
        print("[X] Failed to create virtual environment.")
        sys.exit(1)
else:
    print("[✓] Virtual environment already exists.")

# Determine path to python and pip inside the virtual environment
if sys.platform == "win32":
    venv_python = os.path.join(venv_dir, "Scripts", "python.exe")
    venv_pip = os.path.join(venv_dir, "Scripts", "pip.exe")
else:
    venv_python = os.path.join(venv_dir, "bin", "python")
    venv_pip = os.path.join(venv_dir, "bin", "pip")

# 4. Upgrade pip inside the virtual environment
print("\n[*] Upgrading pip inside environment...")
run_command([venv_python, "-m", "pip", "install", "--upgrade", "pip"])

# 5. Install requirements.txt
print("\n[*] Installing dependencies from requirements.txt...")
requirements_path = os.path.join(os.getcwd(), "requirements.txt")
if os.path.exists(requirements_path):
    rc = run_command([venv_python, "-m", "pip", "install", "-r", "requirements.txt"])
    if rc == 0:
        print("\n[✓] All dependencies installed successfully.")
    else:
        print("\n[X] Failed to install dependencies.")
        sys.exit(1)
else:
    print(f"[X] requirements.txt not found at {requirements_path}")
    sys.exit(1)

print("\n==========================================================")
print("[✓] Setup complete!")
print("    To run your test diagnostic script, use:")
print("    .\\env\\Scripts\\python.exe test_stack.py")
print("==========================================================")
