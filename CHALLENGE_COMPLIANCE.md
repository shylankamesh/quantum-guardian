# Challenge compliance

Source reviewed in full. Wenyu Sun, McGill University, *QFF 2026 Hackathon Gamifying Error Detection, Mitigation and Correction*, 13 slides, official repository revision **e6d8a048e62ee5280077e6a6ab6e9c94c038e691**. The event-wide track is **Beyond**. The project selects the **error detection** track within the McGill challenge. [Official PDF at the reviewed revision](https://github.com/quantumgrad/Qiskit-Fall-Fest-2026/blob/e6d8a048e62ee5280077e6a6ab6e9c94c038e691/QFF26-hackathon-prompts/QFF%2026%20Hackathon%20Gamifying%20Error%20Detection%2C%20Mitigation%20and%20Correction.pdf)

## McGill brief

| Slide | Prompt element | Evidence and status |
|---|---|---|
| 1–3 | Engage students with a quantum-error game and give error-correction context | Implemented through four missions, the methodology page, and the notebook's explanations of parity, feedback, and fault tolerance. |
| 4 | Explore three available technical tracks | Error detection selected. Repetition correction and binary mitigation are supplementary learning exercises. |
| 5 | Pipeline from payload to spacetime check, ancilla syndrome, and postselection | Implemented in spacetime.py. The two-qubit payload uses explicitly constructed conjugated controlled-Z Pauli checks. The Qiskit Paulice package is a cited reference. |
| 5 | Calculate fidelity and compare Clifford-only and T-doped circuits | Implemented using Aer payload density matrices and Qiskit state_fidelity against independent ideal references. All variants use matched noise profiles. |
| 5 | Investigate circuit depth, number of T gates, and check location | Implemented. The saved sweep covers 1 or 3 payload CX gates, 0, 1, or 3 T gates, three placements, and an unchecked control. The laboratory adds a 5-CX option. The Commander mission asks the player to select a placement under resource and acceptance constraints. |
| 5 | Find the best fidelity | Measured and reported for every tested configuration with its acceptance and gate cost. Full span leads within the tested placements and synthetic noise profile. |
| 6 | Explore the advanced mitigation track | Supplementary binary readout calibration is complete. The PNA, SLC, and NoiseLearnerV3 workflows are outside the selected track. |
| 7–8 | Explore the surface-code correction track and lattice-surgery concepts | Outside the selected track. The game demonstrates repetition-code decoding and discusses why resource costs matter. |
| 9 | Distinguish methods and explain practical QEC challenges | Implemented in the missions, limitations and scientific methodology. The project explains why repeated checks, suitable codes, calibrated noise, and hardware constraints matter. |
| 10 | Explain the integration, method, effect, and presentation | Qiskit circuits, reproducible benchmarks, controlled variants, reviewed methodology, and executed notebook. |
| 11–13 | Use learning resources and context | Official Qiskit and Aer references linked. |

## Event submission

- [x] Meaningful Qiskit implementation and reproducible simulator runs.
- [x] README covers problem, method, installation, demo, results, limits, and next steps.
- [x] Demo notebook contains executed results and can run end to end from a standalone copy.
- [x] AI assistance disclosed in the README and a dedicated file.
- [ ] Confirm all participating members' event registration and IQM Resonance accounts with the team.
- [ ] Confirm judge access to the public repository and working notebook, then submit a single team entry using the official form.

The event page gives the deadline as 29 November 2026, 17:00 CET (22:30 IST). Team eligibility and submission are confirmation steps for the entrant. [Event rules](https://www.quantumgrad.com/qiskit-fall-fest-2026/hackathon) · [Submission form](https://docs.google.com/forms/d/e/1FAIpQLSdvtExSVxlkk_BC-Bdo_ZRzVP6OnC9hNToVfChGa-s1c9EXYg/viewform)
