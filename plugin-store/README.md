# CSV Manager Plugin Store

This directory hosts the public plugin catalog that the CSV Manager web panel
consumes on the Plugins page, plus the example plugins it references.

## How the store works

1. The panel fetches `catalog.json` from the URL configured under
   `advanced.plugin_store_url` in `config.json` (by default the raw GitHub URL
   of this file on the `main` branch).
2. Each catalog entry points to a direct download URL of either:
   - a single `.py` file containing a `Plugin` subclass, or
   - a `.zip` archive containing exactly one top level folder with a
     `plugin.py` (or `__init__.py`) inside.
3. The downloaded payload is placed into the application `plugins/` directory,
   loaded immediately and persisted in `plugins.json`.

## Publishing your own plugin

1. Implement the plugin (see `plugins/hello_logger.py` for the smallest
   complete example):

   ```python
   from csvm.plugins.base import Plugin, PluginContext
   from csvm.plugins.metadata import PluginMetadata

   class MyPlugin(Plugin):
       def metadata(self):
           return PluginMetadata(
               name="my_plugin",
               version="1.0.0",
               author="you",
               description_en="What it does (English).",
               description_fa="توضیح فارسی کارکرد افزونه.",
           )

       def on_load(self, context: PluginContext) -> None:
           context.api.subscribe("server.started", lambda e: context.logger.info("started: %s", e.payload))

       def on_unload(self) -> None:
           ...
   ```

2. Host the `.py` file or `.zip` bundle at a stable HTTPS URL.
3. Add an entry to `catalog.json` with bilingual descriptions and open a pull
   request. Keep the entry metadata accurate; entries are validated on fetch.

## Available events

- `server.created`, `server.removed`
- `server.started`, `server.stopped`, `server.crashed`
- `install.started`, `install.finished`, `install.failed`
- `console.line` (payload contains `server_id` and `line`)
- `plugin.installed`, `plugin.removed`
