# GitHub Pages for ai-reports-and-behavior

The site starts with the [questions table](../README.md#start-with-a-question). Edit the questions and reports in the repository, then rebuild to update the site.

## Local preview

Run these commands from the repository root with Node.js 22 or newer and npm. The first command installs the locked dependencies. After installation the preview works offline, even without a GitHub remote.

```sh
npm ci --ignore-scripts
npm run preview
```

Open [the local preview](http://127.0.0.1:4173/ai-reports-and-behavior/). Run `npm run build` to regenerate and check `_site/` without starting the server. The generated files can be recreated from the sources.

GitHub Actions supplies [`GITHUB_REPOSITORY` and `GITHUB_SHA`](https://docs.github.com/en/actions/reference/workflows-and-actions/variables) so readers can follow links to the files used for a particular build. Local previews link to `main` by default. Set `GITHUB_SHA` to the full commit ID to link to a specific version on GitHub.

## First deployment

1. Check what will be visible before publishing. [Pages sites can be public even when the source repository is private](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site). The reports link to files in the repository, so readers will need repository access to inspect those files.
2. On GitHub, open [**Settings → Pages**](https://github.com/jisung-im/ai-reports-and-behavior/settings/pages). Under **Build and deployment**, choose **GitHub Actions** as the [publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site). The [workflow](../.github/workflows/pages.yml) is already included.
3. Open [**Actions → Publish GitHub Pages**](https://github.com/jisung-im/ai-reports-and-behavior/actions/workflows/pages.yml) and click **Run workflow**. Select `main`, then [run the workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow). For the button to appear, the workflow file must be on the default branch.
4. Open the URL in the deployment result. The [default project address](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages) is `https://jisung-im.github.io/ai-reports-and-behavior/`. Check a report and its embedded replay on that URL.

## Publishing updates

Repeat step 3 after the desired changes reach `main`. Each run first checks the [saved results](../REPRODUCING.md), including hashes, tables, claim totals, replays and figure values. It then builds the site and checks its links. Only a successful run can publish `_site/` through the `github-pages` environment. Pushing a commit alone leaves the live site unchanged.
