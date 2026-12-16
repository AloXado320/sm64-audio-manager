#!/bin/bash

# Function to check if a command is available
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check if Python is installed
if ! command_exists python3; then
    echo "Python is not found. Installing..."

    # Detect the package manager
    if command_exists apt; then
        # Install Python for Ubuntu-based distributions
        sudo apt update
        sudo apt install -y python3 python3-pip
    elif command_exists pacman; then
        # Install Python for Arch Linux
        sudo pacman -Sy --noconfirm python
    elif command_exists dnf; then
        # Install Python for Fedora-based distributions
        sudo dnf install -y python3
    else
        echo "Unsupported distribution. Please install Python manually."
        exit 1
    fi

    echo "Python has been installed."
fi

# Install uv only if it is not available yet
if ! command_exists uv; then
    if command_exists pacman; then
        sudo pacman -Sy --noconfirm uv
    elif command_exists dnf; then
        sudo dnf install -y uv
    else
        python3 -m pip install uv
    fi
fi

# Run the GUI. uv creates and syncs .venv only when dependencies change,
# so keeping the venv around makes later launches much faster.
uv run src/gui/gui_main.py
