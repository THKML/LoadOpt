"""
Setup configuration for palletization MVP
"""
from setuptools import setup, find_packages

setup(
    name="palletmvp",
    version="1.0.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "fastapi==0.104.1",
        "pydantic==2.5.0",
        "shapely==2.0.2",
        "numpy==1.26.2",
        "uvicorn==0.24.0",
        "matplotlib==3.8.2",
    ],
    extras_require={
        "dev": [
            "pytest==7.4.3",
            "hypothesis==6.92.0",
            "pytest-cov==4.1.0",
            "ruff==0.1.6",
        ]
    },
    python_requires=">=3.11",
)
