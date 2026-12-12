# Rally public website

The site is an independent static introduction to a computer vision platform in development. It uses HTML, CSS, JavaScript and local assets. No backend, login, upload, inference, API key, package installation or live application session is required.

## Local preview

With Node.js 22 or later, run `npm run dev` from this directory and open [Rally](http://127.0.0.1:4178/). The static server enumerates public files on startup. Restart it after adding pages or assets. Its default host is loopback. The public root can also be mounted below a path with `npm run dev -- --base /rally/`.

## Pages

| File | Purpose |
| --- | --- |
| index.html | Illustrated swing, rotatable shuttle, product capture and wider vision |
| vision.html | Estimated pose explorer, evidence and future domains |
| badminton.html | Reviewing singles and doubles, recording guidance and questions |
| analytics.html | Six synthetic rallies, shot catalogue, local questions and citations |
| about.html | First-person project note drawn from the product brief |
| brief.html | Prepare, copy or download a project brief on the device |
| data.html | Sample boundaries, asset credits, permissions and privacy |

Every page uses the same local shell styles in src/styles.css. Navigation and footer links are present in each document even when scripts are disabled. Update all seven if a route changes. Add new public HTML names explicitly in scripts/build.mjs. The original site’s experience, analytics, investigation and conversation links redirect through src/main.js.

## Content and evidence

The homepage overlay is a drawing. src/shuttle.js renders original three-dimensional geometry with a 2D canvas projection. The Highlights screenshot is from a controlled doubles example in the running app. Its 40-rally example and the interactive six-rally fixture are separate. src/vision.js renders the pre-existing estimates saved in src/pose-data.js on two other generated scenes. See [design decisions](DESIGN.md) and [asset records](docs/asset-provenance.md).

src/catalogue-data.js contains the local sample and question matching. src/catalogue.js and src/investigation.js render the answers and link to records. No remote AI call is made. Leave contactEmail in src/site-config.js empty unless a public business address has been confirmed. The site has no mail service and never submits a brief.

## Release notes

The current revision has source review only. No tests, build or device checks were run. Any existing dist output and the October verification notes belong to an earlier version. The source preview is current.

The optional local basketball reference is ignored by Git. Its poster and caption remain available without the clip. Confirm redistribution rights for the supplied film and poster, and review the first-person About text before publication. The six new illustrations retain their generated PNG originals. Consider responsive, compressed renditions when media processing is authorised.

The static build script is configured to copy allowlisted HTML, src and assets into dist. It includes the film when present. Keep internal documentation, working files, scratch directories and source tooling out of the published root. No deployment was performed.
