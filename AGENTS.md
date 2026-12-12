# FilmStudio

For documentary production, read `skills/cinematic-film/SKILL.md`. Use the checkout's
Python environment if it exists. The root `filmstudio.py` command owns image sourcing and
the archive montage workflow.

1. Research the topic, then create or update the project's `timeline.json` and `assets.json`.
2. Use `filmstudio.py plan` to find archival candidates for the shots. Review the archive
   records before selecting real images. Preserve the credit and reuse terms.
3. Use ImageGen only for explanatory images that the production needs. Record the purpose
   and prompt with `illustrate`. Review the result and use `import-ai` so the film labels it.
   Keep archival evidence sourced to its real record. Never substitute generated imagery for evidence.
4. Run `filmstudio.py build` and check the finished video, script, SRT and credits.
   Omit the music entry if the user asks for a silent film. Archive montage never generates narration.
   Use the narrated scene workflow in the skill when spoken narration is requested.
