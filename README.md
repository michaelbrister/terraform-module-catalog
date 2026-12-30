# Terraform Module Catalog

[Browse the searchable catalog](https://michaelbrister.github.io/terraform-module-catalog/) · [Refresh runs](https://github.com/michaelbrister/terraform-module-catalog/actions/workflows/catalog.yml)

Personal Azure, AWS and Google Cloud modules distributed through GitHub. Expand a module to copy its tagged Git source, open its release documentation or review dependencies. The site refreshes every six hours and on pushes to main. Use **Run workflow** to refresh immediately.

## Cloud sections

| Catalog | Repository | Identifier |
| --- | --- | --- |
| [Azure](https://michaelbrister.github.io/terraform-module-catalog/#azurerm) | terraform-azurerm-NAME | azurerm/NAME |
| [AWS](https://michaelbrister.github.io/terraform-module-catalog/#aws) | terraform-aws-NAME | aws/NAME |
| [GCP](https://michaelbrister.github.io/terraform-module-catalog/#google) | terraform-google-NAME | google/NAME |

Use All clouds to search globally. Each section filters categories, links to its own reports, and displays availability even when no modules have been released. Reports use provider-qualified IDs for modules and dependencies. The global graph includes cross-cloud edges. Provider graphs retain outgoing edges and reverse links to other providers. Readiness waves are computed globally. Only supported module repositories are indexed. Templates and landing-zone roots are excluded.

## Build

Install Python 3.9+, Node.js 20+, Git and GitHub CLI. Sign in to GitHub CLI for discovery. No cloud credentials, Terraform execution or third-party Python packages are required.

- `make check` runs offline tests.
- `make site` generates the public site in `site/`. Discovery reads public non-fork repositories under michaelbrister with the supported prefixes below with stable vMAJOR.MINOR.PATCH tags. The template and unreleased modules are excluded.
- `make local` includes sibling repositories and unpublished folders in `local/`. Open `local/index.html` or read `local/README.md`. Never upload this directory. Only the site directory is deployed.

## Reading the reports

CI shows the latest push run at the default branch commit. Coverage reports check for files and tooling configuration, not test effectiveness. Current dependencies and reverse links describe the default branch or the local checkout. Release dependencies come from the latest stable tag. The parser targets this collection's literal root-level Terraform source assignments, including historical Git names. It does not infer cloud resource relationships, inspect examples or evaluate expressions.

The local readiness report orders pending modules by dependency wave and direct consumer count. Ready for checks means no missing releases or detected pin changes. Validate the module before publishing. Missing dependencies and cycles remain unresolved. Pinned commits are not compared to semantic versions. The catalog does not create releases or deploy cloud resources.
