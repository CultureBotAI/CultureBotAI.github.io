---
layout: default
title: Mech tree directory
description: Find each public Mech’s record tree and see how its entries are grouped.
permalink: /mechs/trees/
---

<nav aria-label="Parent directory"><a class="tree-directory-navigation" href="{{ '/mechs/' | relative_url }}">Back to X-Mech directory</a></nav>

# Mech tree directory

Choose a Mech to explore its categories. Select an entry to see its details and follow the link to the full record.

<ul class="mech-tree-directory" role="list">
{% for project in site.data.mech_trees %}
  <li>
    <h2>{{ project.name | escape }}</h2>
    <p>{{ project.grouping | escape }}{% if project.empty %} The registry currently has no entries.{% endif %}</p>
    <p class="tree-actions">
      {% if project.published %}<a href="{{ project.tree | escape }}">Open {{ project.name | escape }} tree</a>{% endif %}
      {% if project.subset %}<a href="{{ project.subset.url | escape }}">{{ project.subset.label | escape }}</a>{% endif %}
      {% unless project.published %}
        {% if project.catalogue %}
        <a href="{{ project.catalogue | escape }}">Browse {{ project.name | escape }} catalogue</a>
        {% else %}
        {% assign url_parts = project.tree | split: '/' %}
        <a href="https://culturebotai.github.io/{{ url_parts[3] | escape }}/">{{ project.name | escape }} site</a>
        <a href="https://github.com/CultureBotAI/{{ url_parts[3] | escape }}/pull/{{ project.pr }}">{{ project.name | escape }} rollout PR</a>
        {% endif %}
      {% endunless %}
    </p>
  </li>
{% endfor %}
</ul>
