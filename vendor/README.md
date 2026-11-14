# Vendored shell parser

`bashlex==0.18`, installed without dependencies from the PyPI wheel. Used only to parse recorded shell syntax; it does not execute commands. Source and documentation: https://github.com/idank/bashlex

The distribution's GPL-3.0-or-later license and metadata are retained in `bashlex-0.18.dist-info/`. No package download is performed when the hub starts. Quoted heredoc bodies are conservatively masked before parsing, and unsupported/dynamic constructs remain unclassified or unscoped. No shell expansion/evaluation is performed by the hub.
