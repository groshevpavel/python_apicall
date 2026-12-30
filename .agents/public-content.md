# Keep the public project independent

Apply these rules to all repository content and Git metadata, including
source, tests, fixtures, examples, documentation, generated files, CI,
filenames, branch names, commits, tags and release notes.

- Never include the names or branding of employers, customers or internal
  projects. Keep corporate email addresses, internal domains, network
  addresses, repository URLs and machine-specific paths out of the project.
- Do not use internal project IDs, ticket keys, service names, schema names,
  model names or other identifiers copied from a private system. Do not
  repeat them in instructions, comments or examples of prohibited content.
- Use synthetic data, neutral entities such as orders and reserved domains
  such as `orders.test`. Build test schemas locally. Exercise optional
  libraries through their interfaces without importing their private fixtures.
- Keep necessary public dependency names, public API endpoints in documented
  integrations and required license or attribution notices.

## Before sharing changes

1. Review the diff, new files, paths and generated artifacts for private
   identifiers. Check the content of examples and error output as well.
2. Before creating a commit or annotated tag, check `git var GIT_AUTHOR_IDENT`
   and `git var GIT_COMMITTER_IDENT`. Use the owner's GitHub noreply address
   in this repository. Check for environment overrides and inherited author
   metadata. Never change global Git settings for this project.
3. If an identifier is already published, report its location without
   repeating private values in public material. Treat rewriting published
   history or replacing release tags as a separate decision.
