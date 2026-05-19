#!/bin/bash
# Install TinyTeX to user directory
# This script installs a minimal LaTeX distribution without requiring sudo

set -e

echo "Installing TinyTeX (minimal LaTeX distribution)..."

# Download and install TinyTeX
cd ~
wget -qO- "https://yihui.org/tinytex/install-bin-unix.sh" | sh

# Add to PATH for current session
export PATH="$HOME/.TinyTeX/bin/x86_64-linux:$PATH"

# Install required LaTeX packages
tlmgr install amsmath graphics hyperref

echo ""
echo "✓ TinyTeX installed successfully!"
echo ""
echo "To use pdflatex, add this to your ~/.bashrc:"
echo "export PATH=\"\$HOME/.TinyTeX/bin/x86_64-linux:\$PATH\""
echo ""
echo "Then run: source ~/.bashrc"
echo ""
echo "Or for this session only, run:"
echo "export PATH=\"\$HOME/.TinyTeX/bin/x86_64-linux:\$PATH\""
