# Assess-Matrix static design prototype

Open `index.html` in a browser. It is a separate, responsive application mockup built with plain HTML, CSS, and JavaScript. It does not call the Assess-Matrix backend, read application data, or save records. Every displayed person, module, mark, and notification is synthetic.

## Explore

- Choose a role from the left sidebar. The role picker switches between Administrator, Lecturer, Student Affairs, and Student workspaces.
- Open each route from the role navigation. The `Route index` page at `#/_sitemap` lists all screens, including public routes.
- Resize to a narrow viewport to see the mobile drawer and bottom navigation.
- Try the theme toggle, search filters, sample actions, dialogs, and component library. Action confirmations explain that the workflow is a prototype and do not save data.
- Use `#/_components` for the shared component states.

The page registry in `prototype.js` covers the 37 static routes emitted by Expo plus a dedicated component library page. `styles.css` contains the responsive design tokens and components.
