# Benchmark Description

## Public Validation Benchmark

The Validation Phase uses the 28 public benchmark functions from CEC 2025. The first 24 use the same base function across nodes within an instance. The last four use different base functions across groups of nodes. Rotations, shifts and node-specific perturbations are fixed.

| Function | Type | Nodes | Perturbation weight | Base function(s) |
|---|---|---:|---:|---|
| F1 | Homogeneous – Group I | 20 | 10 | Elliptic |
| F2 | Homogeneous – Group I | 20 | 10 | Rosenbrock |
| F3 | Homogeneous – Group I | 20 | 10 | Schwefel |
| F4 | Homogeneous – Group I | 20 | 10 | Griewank |
| F5 | Homogeneous – Group II | 20 | 100 | Elliptic |
| F6 | Homogeneous – Group II | 20 | 100 | Rosenbrock |
| F7 | Homogeneous – Group II | 20 | 100 | Schwefel |
| F8 | Homogeneous – Group II | 20 | 100 | Griewank |
| F9 | Homogeneous – Group III | 40 | 10 | Elliptic |
| F10 | Homogeneous – Group III | 40 | 10 | Rosenbrock |
| F11 | Homogeneous – Group III | 40 | 10 | Schwefel |
| F12 | Homogeneous – Group III | 40 | 10 | Griewank |
| F13 | Homogeneous – Group IV | 40 | 100 | Elliptic |
| F14 | Homogeneous – Group IV | 40 | 100 | Rosenbrock |
| F15 | Homogeneous – Group IV | 40 | 100 | Schwefel |
| F16 | Homogeneous – Group IV | 40 | 100 | Griewank |
| F17 | Homogeneous – Group V | 81 | 10 | Elliptic |
| F18 | Homogeneous – Group V | 81 | 10 | Rosenbrock |
| F19 | Homogeneous – Group V | 81 | 10 | Schwefel |
| F20 | Homogeneous – Group V | 81 | 10 | Griewank |
| F21 | Homogeneous – Group VI | 81 | 100 | Elliptic |
| F22 | Homogeneous – Group VI | 81 | 100 | Rosenbrock |
| F23 | Homogeneous – Group VI | 81 | 100 | Schwefel |
| F24 | Homogeneous – Group VI | 81 | 100 | Griewank |
| F25 | Heterogeneous | 40 | 10 | Elliptic / Rosenbrock |
| F26 | Heterogeneous | 40 | 10 | Elliptic / Schwefel |
| F27 | Heterogeneous | 40 | 10 | Rosenbrock / Schwefel |
| F28 | Heterogeneous | 40 | 10 | Rosenbrock / Griewank |

## Hidden Test Benchmark

The Test Phase uses 28 independently generated instances. Each phase has its own F1–F28 labels. Matching labels do not imply identical instances.

| Category | Functions | Construction |
|---|---:|---|
| Single | 12 | One base function with varying network sizes and perturbations |
| Hybrid | 8 | Two scaled components with independent transformations |
| Heterogeneous | 8 | Different base functions and local optima across node groups |

The test suite uses Elliptic, Rosenbrock, Schwefel, Griewank, Rastrigin and Ackley components. Instance assignments, graph configurations and transformation parameters remain confidential.
