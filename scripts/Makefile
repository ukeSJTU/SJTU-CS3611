# Makefile to generate PNG images from Mermaid charts in markdown files

# Configuration variables
MMDC = mmdc
DOCS_DIR = ../docs
SEQUENCES_DIR = $(DOCS_DIR)/sequences
OUTPUT_DIR = $(SEQUENCES_DIR)/images
THEME = forest
SCALE = 3
BACKGROUND = transparent

# Find all markdown files in the sequences directory
MD_FILES = $(wildcard $(SEQUENCES_DIR)/*.md)
# Generate list of corresponding PNG files
PNG_FILES = $(patsubst $(SEQUENCES_DIR)/%.md,$(OUTPUT_DIR)/%.png,$(MD_FILES))

# Default target
all: $(PNG_FILES)

# Rule to generate PNG from markdown
$(OUTPUT_DIR)/%.png: $(SEQUENCES_DIR)/%.md
	@mkdir -p $(OUTPUT_DIR)
	@echo "Generating $@ from $<..."
	@$(MMDC) -i $< -o $@ -b $(BACKGROUND) -t $(THEME) -s $(SCALE)

# Clean target to remove all generated PNG files
clean:
	@echo "Cleaning up generated PNG files..."
	@rm -rf $(OUTPUT_DIR)

# List all markdown files that would be processed
list:
	@echo "Markdown files to process:"
	@for file in $(MD_FILES); do echo "  $$file"; done
	@echo "Output PNG files:"
	@for file in $(PNG_FILES); do echo "  $$file"; done

# Help target
help:
	@echo "Mermaid Chart Generator Makefile"
	@echo ""
	@echo "Available targets:"
	@echo "  all     - Generate all PNG files from markdown files (default)"
	@echo "  clean   - Remove all generated PNG files"
	@echo "  list    - List all markdown files that would be processed"
	@echo "  help    - Display this help message"
	@echo ""
	@echo "Configuration:"
	@echo "  MMDC       = $(MMDC)"
	@echo "  DOCS_DIR   = $(DOCS_DIR)"
	@echo "  SEQUENCES_DIR = $(SEQUENCES_DIR)"
	@echo "  OUTPUT_DIR = $(OUTPUT_DIR)"
	@echo "  THEME      = $(THEME)"
	@echo "  SCALE      = $(SCALE)"
	@echo "  BACKGROUND = $(BACKGROUND)"

.PHONY: all clean list help 