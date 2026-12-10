## ADDED Requirements

### Requirement: Each challenge is a folder with documentation and an entry point

The Q-Radar scenario SHALL contain one folder per hackathon challenge, named `challenge-0-setup`,
`challenge-1-build`, `challenge-2-monitor`, `challenge-3-evaluate` and `challenge-4-deploy`, matching the naming used
by the `factory`, `claims` and `callcenter` scenarios. Each folder MUST contain a `README.md` and at least one
runnable entry point for that challenge, except `challenge-0-setup`, whose entry point is the infrastructure script.

#### Scenario: Locating the work for a challenge

- **WHEN** a reader opens `qradar/challenge-3-evaluate/`
- **THEN** the folder contains a `README.md` describing challenge 3 and the entry point that runs the evaluation
- **AND** no other challenge folder is needed to understand or run it

#### Scenario: Running a challenge from its own folder

- **WHEN** the entry point in a challenge folder is executed with the documented command
- **THEN** it completes without the caller first setting `PYTHONPATH` or any other environment variable beyond those
  already documented in `.env`

### Requirement: Shared code is imported, never found by path manipulation

Code shared by more than one challenge SHALL live in an installable package at the scenario root and be imported by
name. No file under `qradar/` MUST contain a `sys.path` modification, and no file MUST compute the location of
another folder by counting parent directories in order to import from it.

#### Scenario: A challenge entry point uses the shared package

- **WHEN** an entry point in a challenge folder needs pipeline, agent or validation code
- **THEN** it imports it as `from qradar_core import ...`
- **AND** the import resolves through the installed package, not through a path inserted at runtime

#### Scenario: No path manipulation remains

- **WHEN** the files under `qradar/` are searched for `sys.path.insert`, `sys.path.append` or `sys.path =`
- **THEN** no match is found

### Requirement: Dependencies point from challenges into the shared package only

A module inside a challenge folder MAY import from the shared package. No module outside a challenge folder MUST
import from a challenge folder, and no challenge folder MUST import from another challenge folder. Challenge entry
points SHALL be limited to argument handling, calling the shared package and presenting output; behaviour relied upon
by more than one challenge belongs in the package.

#### Scenario: A sideways import is rejected

- **WHEN** any module under `qradar/` imports a module that lives in a challenge folder
- **AND** that importing module is not inside the same challenge folder
- **THEN** the structure test fails and names both files

### Requirement: Each challenge states its success criteria and the evidence for them

Every challenge `README.md` SHALL state the challenge objective, the success criteria for that challenge, the command
that demonstrates it, and a reference to the artefact that evidences the result. Where the implementation deviates
from the challenge as written, the README MUST state the deviation and the reason for it.

#### Scenario: An assessor checks one challenge

- **WHEN** an assessor opens a challenge `README.md`
- **THEN** they find the objective, a checklist of success criteria, one command to run, and a link to the evidence
  for each criterion
- **AND** any criterion that is not met literally is marked with a stated deviation and reason

### Requirement: The deviation from the template layout is documented at the scenario root

The shared package, the data files and the test suite SHALL sit at the scenario root rather than inside a challenge
folder, because four challenges and the test suite all depend on them. `qradar/README.md` MUST state this deviation,
state which folders it concerns, and give the reason.

#### Scenario: A reader familiar with the template opens the scenario

- **WHEN** a reader who knows `factory/` opens `qradar/README.md`
- **THEN** the challenge table and the stated deviation appear before any architecture detail
- **AND** the reason given refers to the size of the shared package relative to the template's duplicated code

### Requirement: Challenge 4 documents the substitution for the Foundry portal workflow

`challenge-4-deploy/README.md` SHALL document which part of the challenge is satisfied by the Agent Framework
workflow, which part substitutes for the Foundry portal, and what the portal did when it was attempted. The code that
attempts the portal workflow MUST remain in the repository together with the error it produced.

#### Scenario: The portal workflow cannot be created

- **WHEN** the portal workflow step is attempted against Foundry and fails
- **THEN** `challenge-4-deploy/README.md` names the failure and shows the error text
- **AND** it maps each portal deliverable — designer, playground, run history, traces — to the counterpart in the
  Agent Framework workflow and the dashboard
- **AND** the attempting code is still present and still runnable

### Requirement: The reorganisation changes no runtime behaviour

The layout change SHALL NOT alter the pipeline, the agents, validation, the workflow graph or the report contract. A
run with the same input MUST produce the same report before and after, value for value.

#### Scenario: The test suite passes unchanged

- **WHEN** the backend and workflow test suites run after the reorganisation
- **THEN** the same tests pass as before, with changes limited to paths and fixtures
- **AND** no test is deleted or skipped to accommodate the new layout

#### Scenario: An offline run is unchanged

- **WHEN** an offline run is executed with the demo error injected, before and after the reorganisation
- **THEN** both runs report the same iterations, the same validation outcome and the same recommendations
