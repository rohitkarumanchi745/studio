# Diagram sources

Each `.mmd` file here is the Mermaid source of the PNG with the same name in
[`../images`](../images). The pages show the PNGs, not Mermaid blocks, because
GitHub on phones and the GitHub app do not render Mermaid.

To change a diagram, edit its `.mmd` file and render it again, for example:

```bash
npx -y @mermaid-js/mermaid-cli \
  -i overview.mmd -o ../images/overview.png \
  -s 2 -b white
```

Keep flowcharts top-to-bottom (`flowchart TB`) and labels short, so the image
stays readable at a phone's width.
