---
layout: default
title: Mech tree directory
description: Find each public Mech’s record tree and see how its entries are grouped.
permalink: /mechs/trees/
---

[X-Mech directory]({{ '/mechs/' | relative_url }}){: .tree-directory-navigation}

# Mech tree directory

Each project groups its records using its own catalogue. Open a published tree to browse categories and follow an entry to its full record. While a tree is in review, you can visit the project site or follow its rollout PR.

<ul class="mech-tree-directory">
{% for project in site.data.mech_trees %}
  <li>
    <h2>{{ project.name | escape }}</h2>
    <p>{{ project.grouping | escape }}</p>
    <p class="tree-actions">
      {% if project.published %}<a href="{{ project.tree | escape }}">Open {{ project.name | escape }} tree</a>{% endif %}
      {% if project.subset %}<a href="{{ project.subset.url | escape }}">{{ project.subset.label | escape }}</a>{% endif %}
      {% unless project.published %}
        {% assign url_parts = project.tree | split: '/' %}
        <a href="https://culturebotai.github.io/{{ url_parts[3] | escape }}/">{{ project.name | escape }} site</a>
        <a href="https://github.com/CultureBotAI/{{ url_parts[3] | escape }}/pull/{{ project.pr }}">{{ project.name | escape }} rollout PR</a>
      {% endunless %}
    </p>
  </li>
{% endfor %}
</ul>
