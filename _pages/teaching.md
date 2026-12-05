---
layout: page
permalink: /teaching/
title: teaching
description: Courses taught by Prof. Shin
nav: true
nav_order: 6
---

{% assign teaching_data = site.data.admin_data.teaching %}

{% if teaching_data %}

{% assign current = teaching_data | where: "is_current", true %}
{% assign past = teaching_data | where: "is_current", false %}

## Current Courses

### KAIST

<p class="teach-note">(All courses are graduate-level unless otherwise noted.)</p>

<ul class="teach-list">
{% for c in current %}
  <li>
    {% if c.course_code and c.course_code != "" %}<span class="teach-code">{{ c.course_code }}</span>{% endif %}
    <span class="teach-name">{{ c.course_name }}</span>
    {% if c.topics %}<span class="teach-term">Topics: {{ c.topics }}</span>{% endif %}
  </li>
{% endfor %}
</ul>

{% if past.size > 0 %}

---

## Past Courses

<ul class="teach-list">
{% for c in past %}
  <li>
    {% if c.course_code and c.course_code != "" %}<span class="teach-code">{{ c.course_code }}</span>{% endif %}
    <span class="teach-name">{{ c.course_name }}</span>
    {% if c.semester %}<span class="teach-term">{{ c.semester }}</span>{% endif %}
  </li>
{% endfor %}
</ul>
{% endif %}

{% else %}

<!-- Fallback: 기존 하드코딩 데이터 -->

## Current Courses

### KAIST Graduate School of Business

**MGT 562 - Business Analytics**

- Graduate level course on data analytics for business decision-making
- Topics: Machine Learning, Deep Learning, NLP, Causal Inference

**MGT 565 - IT and Strategy**

- Graduate level course on strategic implications of IT
- Topics: Platform Economics, AI/IT Economics, Digital Transformation

---

## Past Courses

- Business Analytics (2023-2024)
- IT and Strategy (2023-2024)
- Data Science for Business (2022-2023)

{% endif %}
