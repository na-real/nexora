"""Pydantic schemas for validating structured AI JSON responses."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class JobExtractionSchema(BaseModel):
    extracted_title: str = ""
    extracted_company: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    technical_skills: list[str] = Field(default_factory=list)
    soft_skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    required_experience: str = ""
    education_requirements: str = ""
    tools_technologies: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    important_keywords: list[str] = Field(default_factory=list)


class ResumeEducationItem(BaseModel):
    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    start_date: str = ""
    graduation_date: str = ""
    gpa: str = ""
    coursework: str = ""


class ResumeExperienceItem(BaseModel):
    company: str = ""
    position: str = ""
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    responsibilities: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)


class ResumeProjectItem(BaseModel):
    title: str = ""
    description: str = ""
    technologies: list[str] = Field(default_factory=list)
    outcomes: str = ""
    github_url: str = ""


class ResumeExtractionSchema(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""
    summary: str = ""
    education: list[ResumeEducationItem] = Field(default_factory=list)
    experience: list[ResumeExperienceItem] = Field(default_factory=list)
    projects: list[ResumeProjectItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


class ResumeComparisonSchema(BaseModel):
    matching_skills: list[str] = Field(default_factory=list)
    relevant_projects: list[str] = Field(default_factory=list)
    relevant_experience: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    missing_qualifications: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    important_keywords: list[str] = Field(default_factory=list)
    less_relevant_content: list[str] = Field(default_factory=list)
    potential_improvements: list[str] = Field(default_factory=list)


class TailoringSuggestionItem(BaseModel):
    section_key: str
    section_title: str
    original_text: str = ""
    proposed_text: str
    reason: str
    related_requirement: str = ""
    supporting_evidence: str = ""


class ResumeImprovementSchema(BaseModel):
    suggestions: list[TailoringSuggestionItem] = Field(default_factory=list)
    recommended_section_order: list[str] = Field(default_factory=list)
    overall_strategy: str = ""


class SkillClassificationItem(BaseModel):
    skill: str
    status: Literal[
        "matched",
        "existing_additional",
        "missing_mandatory",
        "missing_preferred",
        "requires_confirmation",
        "future_learning",
    ]
    priority: Literal["high", "medium", "low"] = "medium"
    note: str = ""


class SkillGapSchema(BaseModel):
    matched_skills: list[str] = Field(default_factory=list)
    existing_additional_skills: list[str] = Field(default_factory=list)
    missing_mandatory_skills: list[str] = Field(default_factory=list)
    missing_preferred_skills: list[str] = Field(default_factory=list)
    skills_requiring_confirmation: list[str] = Field(default_factory=list)
    learning_priorities: list[SkillClassificationItem] = Field(default_factory=list)


class CoverLetterGenerationSchema(BaseModel):
    opening: str
    body_paragraphs: list[str] = Field(default_factory=list)
    closing: str
    full_text: str


class ATSFeedbackSchema(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    summary_feedback: str = ""
