-- Rex Files: native command-palette picker for right-click / "Open with..." menu.
-- Add to ~/.config/rex/init.lua (or run `rex-files init lua >> ~/.config/rex/init.lua`)
-- and reload with `rex config reload`.
rex.action{
  name = "rex_files_pick",
  title = "Rex Files: Choose Action",
  args = {
    title = "string",
    placeholder = "string?",
    items = "array",
  },
  run = function(ctx, args)
    local id, why = rex.ui.pick{
      title = args.title,
      placeholder = args.placeholder or "Filter actions or apps…",
      items = args.items,
    }
    return { id = id, why = why }
  end,
}
