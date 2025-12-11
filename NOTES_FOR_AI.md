# Notes for AI Assistant

## 1. Project Overview
**AI-Driven Video Automation System** that processes video files to generate DaVinci Resolve XML timelines for automated editing. The system extracts audio, transcribes speech (multi-language), analyzes visual content, and makes intelligent editing decisions to create production-ready timelines with A-roll assembly, B-roll matching, music integration, audio cleanup, and color grading.

## 2. Code Quality Standards
**Production-level code required:**
- Write clean, maintainable, well-documented code
- Include proper error handling and logging
- Add type hints for all functions
- Follow Python best practices (PEP 8)
- Use meaningful variable and function names
- Add docstrings for all classes and methods

## 3. Verify Changes Before Committing
**Always check dependencies:**
- Before editing any file if necessary wihotut wasitng tokens, read its parent files and supporting files
- Verify imports and function calls won't break
- Check if changes affect downstream pipeline steps
- Test changes before committing
- Ensure backward compatibility when possible

## 4. Modular Architecture
**Keep code modular:**
- Each step in pipeline should be independent
- Use clear interfaces between components
- Separate concerns (data processing, analysis, output)
- Reusable utility functions in `src/utils/`
- Configuration centralized in `src/config.py`

## 5. No Unnecessary Modules
**Minimize dependencies:**
- Only create new modules when truly needed
- Consolidate similar functionality
- Remove unused code promptly
- Keep the codebase lean and focused

## 6. Update Documentation on Pipeline Changes
**Critical: Always update `PIPELINE.md` when editing pipeline code:**
- Document what each step does
- Note input/output formats
- Update data flow diagrams
- Keep it short and concise
- Reflect current implementation accurately

## 7. Dependency Management
**Keep requirements up to date:**
- After installing any library: `pip freeze > requirements.txt`
- Document why each major dependency is needed
- Pin versions for reproducibility
- Test with fresh venv periodically

## 8. Major Changes Go in README
**Update README.md for:**
- New features added
- Breaking changes
- Installation/setup changes
- Usage examples
- Performance improvements

## 9. Ask Questions Before Coding
**When in doubt:**
- Ask for clarification on requirements
- Confirm architectural decisions
- Verify assumptions about user needs
- Discuss trade-offs (speed vs quality, simplicity vs features)
- Get approval before major refactoring

---

**Remember: Quality over speed. Production-ready code matters more than quick hacks.**
