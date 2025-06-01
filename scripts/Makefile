# Makefile to generate PNG images from Mermaid charts in markdown files

# Configuration variables
MMDC = mmdc
DOCS_DIR = ../docs
SEQUENCES_DIR = $(DOCS_DIR)/sequences
ASSETS_DIR = $(DOCS_DIR)/assets
THEME = forest
SCALE = 3
BACKGROUND = transparent

# Find all markdown files in the directories
SEQUENCE_MD_FILES = $(wildcard $(SEQUENCES_DIR)/*.md)
ARCHITECT_MD_FILES = $(DOCS_DIR)/architect.md
ALL_MD_FILES = $(SEQUENCE_MD_FILES) $(ARCHITECT_MD_FILES)

# Generate list of corresponding PNG files
SEQUENCE_PNG_FILES = $(patsubst $(SEQUENCES_DIR)/%.md,$(ASSETS_DIR)/sequences_%.png,$(SEQUENCE_MD_FILES))
ARCHITECT_PNG_FILES = $(ASSETS_DIR)/architect.png
ALL_PNG_FILES = $(SEQUENCE_PNG_FILES) $(ARCHITECT_PNG_FILES)

# Default target
all: $(ALL_PNG_FILES)

# Target for sequence diagrams only
sequences: $(SEQUENCE_PNG_FILES)

# Target for architect diagram only
architect: $(ARCHITECT_PNG_FILES)

# Rule to generate PNG from sequence markdown files
$(ASSETS_DIR)/sequences_%.png: $(SEQUENCES_DIR)/%.md
	@mkdir -p $(ASSETS_DIR)
	@echo "Generating $@ from $<..."
	@$(MMDC) -i $< -o $@ -b $(BACKGROUND) -t $(THEME) -s $(SCALE)

# Rule to generate PNG from architect markdown file
$(ASSETS_DIR)/architect.png: $(DOCS_DIR)/architect.md
	@mkdir -p $(ASSETS_DIR)
	@echo "Generating $@ from $<..."
	@$(MMDC) -i $< -o $@ -b $(BACKGROUND) -t $(THEME) -s $(SCALE)

# Clean target to remove all generated PNG files
clean:
	@echo "Cleaning up generated PNG files..."
	@rm -f $(SEQUENCE_PNG_FILES) $(ARCHITECT_PNG_FILES)

# List all markdown files that would be processed
list:
	@echo "Markdown files to process:"
	@echo "  Sequence files:"
	@for file in $(SEQUENCE_MD_FILES); do echo "    $$file"; done
	@echo "  Architect file:"
	@echo "    $(ARCHITECT_MD_FILES)"
	@echo "Output PNG files:"
	@echo "  Sequence PNGs:"
	@for file in $(SEQUENCE_PNG_FILES); do echo "    $$file"; done
	@echo "  Architect PNG:"
	@echo "    $(ARCHITECT_PNG_FILES)"

# Help target
help:
	@echo "Mermaid Chart Generator Makefile"
	@echo ""
	@echo "Available targets:"
	@echo "  all       - Generate all PNG files from markdown files (default)"
	@echo "  sequences - Generate only sequence diagram PNGs"
	@echo "  architect - Generate only architecture diagram PNG"
	@echo "  clean     - Remove all generated PNG files"
	@echo "  list      - List all markdown files that would be processed"
	@echo "  help      - Display this help message"
	@echo ""
	@echo "Configuration:"
	@echo "  MMDC       = $(MMDC)"
	@echo "  DOCS_DIR   = $(DOCS_DIR)"
	@echo "  SEQUENCES_DIR = $(SEQUENCES_DIR)"
	@echo "  ASSETS_DIR = $(ASSETS_DIR)"
	@echo "  THEME      = $(THEME)"
	@echo "  SCALE      = $(SCALE)"
	@echo "  BACKGROUND = $(BACKGROUND)"

.PHONY: all sequences architect clean list help 