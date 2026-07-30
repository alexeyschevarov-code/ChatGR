"""Plugin system for themes and games."""
import importlib.util
import os

def load_plugins(plugin_dir):
    """Dynamically load plugins from directory."""
    plugins = []
    for file in os.listdir(plugin_dir):
        if file.endswith('.py'):
            spec = importlib.util.spec_from_file_location(file, os.path.join(plugin_dir, file))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            plugins.append(module)
    return plugins

def add_theme_plugin(theme_name, handler):
    """Example to add new theme."""
    print(f"Plugin loaded for theme: {theme_name}")
    # register handler
    return handler

# Example usage in core
if __name__ == "__main__":
    plugins = load_plugins("plugins")
    print("Plugins loaded:", len(plugins))