# C3DC Release 11 (version 2.1.0)

### December 2026 | Release Notes

This combined data and software release introduces new datasets and features to the C3DC application. Major software updates (v2.1.0) include a new Imaging Data table that provides links directly to the Imaging Data Commons and a consolidated Participants table which allows faster and more complete data review. This release also includes additional data (Data Release 11): two new datasets and updates to seven existing datasets.

### Data Updates

This release introduces two new datasets, as well as updates to existing datasets:

#### New Datasets Indexed

- Kids First: Genomic Analysis of Pediatric Rhabdomyosarcoma ([phs004306](https://clinicalcommons.ccdi.cancer.gov/studies/phs004306))
- Frameshift mutation profiling of Constitutional Mismatch Repair Deficiency Syndrome patients ([phs004017](https://clinicalcommons.ccdi.cancer.gov/studies/phs004017))

#### Updated Datasets

- Molecular Characterization Initiative ([phs002790](https://clinicalcommons.ccdi.cancer.gov/studies/phs002790)): RNA-seq data
- PIVOT: RNA fusion data files for five studies:
  - Pediatric In Vivo Testing Program -Sarcoma, Kidney, and Liver Cancers ([phs003160](https://clinicalcommons.ccdi.cancer.gov/studies/phs003160))
  - Pediatric In Vivo Testing Program - Sarcomas and other Solid Tumors ([phs003161](https://clinicalcommons.ccdi.cancer.gov/studies/phs003161))
  - CCDI Pediatric In Vivo Testing Program - Orthotopic CNS Tumors ([phs003162](https://clinicalcommons.ccdi.cancer.gov/studies/phs003162))
  - Pediatric In Vivo Testing Program – Neuroblastoma ([phs003163](https://clinicalcommons.ccdi.cancer.gov/studies/phs003163))
  - CCDI Pediatric In Vivo Testing Program – Leukemia ([phs003164](https://clinicalcommons.ccdi.cancer.gov/studies/phs003164))
- Metastatic Osteosarcoma Spatial Profiling ([phs003975](https://clinicalcommons.ccdi.cancer.gov/studies/phs003975)): Update in consent code

### Application Updates

With this release, we have enhanced the Explore Dashboard, made improvements to other areas of the application, and addressed a few bugs:

- Explore Dashboard enhancements:
  - Added a new table to the Explore Dashboard that integrates with the Imaging Data Commons, allowing users to explore imaging data available for study participants
  - Consolidated some of the initial tables in the Explore Dashboard (participants, diagnosis, treatments, treatment response, and survival) into a single Participant table for easier data interpretation
  - Adjusted Explore Dashboard “donut charts” to display largest category by default
- Cohort Analyzer improvements:
  - Changed the Survival chart title for clarity
  - Removed pie and line charts as an option for non-numeric data fields
- Study Details page improvements:
  - Added Imaging Data Commons links on the Molecular Characterization Initiative study page
  - Added links from applicable Study Details pages to CCDI cBioPortal
  - Aligned header graphics across Studies and Study Detail pages
- Other improvements:
  - Added a redirect from the old /explore URL to the Explore Participants page
  - Routine security patches
  - Bug fixes

| Property | Value |
| --- | --- |
| id | c3dc_release_202612 |
| version | v2.1.0 |
| releaseNumber | 11 |
| latestUpdate | true |
| latestUpdateOrder | 1 |
| slug | New datasets, imaging data links, and a consolidated Participant table |
| releaseType | app & data |


# C3DC Release 10 (version 2.0.1)

### November 2026 | Release Notes

This release introduces multiple new datasets, as well as updates to existing datasets:

#### New Datasets Indexed

- CCDI Pediatric In Vivo Testing Program - Orthotopic CNS Tumors ([phs003162](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs003162))
- Uncovering the roots of childhood soft tissue and bone cancers ([phs002827](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002827))
- CCDI Pediatric In Vivo Testing Program – Osteosarcoma ([phs004232](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs004232))
- Metastatic Osteosarcoma snMultiome Profiling ([phs004490](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs004490))

#### Updated Datasets

- Genomic sequencing of Pediatric Rhabdomyosarcoma ([phs000720](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000720))
- Childhood Cancer Survivor Study (CCSS) ([phs001327](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001327))
- Molecular Characterization Initiative ([phs002790](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002790))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002517))
- Gabriella Miller Kids First Pediatric Research Program in Genetics at the Intersection of Childhood Cancer and Birth Defects ([phs001846](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001846))
- Comprehensive Genomic Sequencing of Pediatric Cancer Cases (CMRI/KUCC) ([phs002529](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002529))

| Property | Value |
| --- | --- |
| id | c3dc_release_202611 |
| version | v2.0.1 |
| releaseNumber | 10 |
| slug | Four new datasets and updates to six existing studies |
| releaseType | data only |


# C3DC Release 9 (version 2.0.0)

### September 10, 2026 | Release Notes

This release introduces multiple new datasets and key enhancements to the C3DC application, bringing in functionality from the CCDI Hub Explore Dashboard to create a cohesive user experience. CCDI’s updated Explore Dashboard provides additional filters organized into separate Participant- and File-centric views which provides more granular search capabilities on the updated CCDI Data Model and its latest data. This release also includes a new look and feel for the Cohort Analyzer tool.

### Data Updates

With the new Explore Dashboard, we are now displaying file-centric information about the studies, participants, and samples available in CCDI. This allows users to see which files are available based on their filter criteria. Users can then create a manifest with the associated file identifiers, which can be used to request the files directly on the Cancer Genomics Cloud platform.

#### New Datasets Indexed

- Gabriella Miller Kids First Pediatric Research Program in Enchondromatoses and Related Malignant Tumors ([phs001987](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001987))
- A cohort of Hispanic children with acute lymphoblastic leukemia; Bloom syndrome in a Mexican American family with rhabdomyosarcoma ([phs002823](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002823))
- Metastatic Osteosarcoma Spatial Profiling ([phs003975](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs003975))
- Single cell RNA sequencing of metastatic adrenocortical carcinoma ([phs003987](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs003987))
- Childhood Cancer Data Initiative (CCDI): Admixture Analysis of Acute Lymphoblastic Leukemia in African American Children - The ADMIRAL Study ([phs004222](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs004222))

#### Updated Datasets

- Childhood Cancer Survivor Study (CCSS) ([phs001327](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001327))
- Gabriella Miller Kids First Pediatric Research Program in Germline and Somatic Variants in Myeloid Malignancies in Children ([phs002187](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002187))
- Gabriella Miller Kids First Pediatric Research Program in Pediatric T-Cell Acute Lymphoblastic Leukemia ([phs002276](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002276))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002517))
- Molecular Characterization Initiative ([phs002790](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002790))
- Feasibility and Clinical Utility of Whole Genome Profiling in Pediatric and Young Adult Cancers ([phs002620](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002620))
- Clonal evolution during metastatic spread in high-risk neuroblastoma ([phs003111](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs003111))

### Application Updates

With this release, we have expanded the ability to search our CCDI datasets by bringing in addition functionality from the CCDI Hub Explore Dashboard and creating a single, cohesive place for participant and file exploration.

- Explore Dashboard
  - The updated Explore Dashboard includes a specific view for participant-level information, with more intuitive organization of the facets, widgets, and tables.
  - There is now also a new file-centric page which allows users to see which files are available based on their filter criteria and create a manifest which can be used to request the files directly on the Cancer Genomics Cloud platform.
- Cohort Analyzer:
  - The Cohort Analyzer has been revamped with a new, more user-friendly layout.
- Studies
  - The list of studies on the Studies page includes more data (sample and file counts) about each study upfront.
  - The corresponding study details pages were also expanded to include consent codes, publication links, and a Study Profile chart showing the diagnoses, anatomic sites, and data categories within each study.
- Data Model
  - The data model was updated to CCDI DCC Data Model Version v1.0.0.
- Other
  - We have expanded the information covered by our global search functionality to include more metadata and improved the organization of and interaction with search results.

| Property | Value |
| --- | --- |
| id | c3dc_release_09102026 |
| version | v2.0.0 |
| releaseNumber | 9 |
| slug | Unified participant and file exploration with an enhanced Cohort Analyzer |
| releaseType | app & data |


# C3DC Release 8 (version 1.8.0)

### February 4, 2026 | Release Notes

This release introduces key enhancements to the C3DC application, improving data exploration, cohort management, Cohort Analyzer and updates to data model to better support pediatric cancer research.

### Data Updates

#### New Datasets

- Gabriella Miller Kids First (GMKF) Pediatric Research Program in Susceptibility to Ewing Sarcoma Based on Germline Risk and Familial History of Cancer ([phs001228](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001228.v3.p2))
- Gabriella Miller Kids First Pediatric Research Program: An Integrated Clinical and Genomic Analysis of Treatment Failure in Pediatric Osteosarcoma ([phs001714](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001714.v1.p1))
- Kids First Pediatric Research Study in Familial Predisposition to Hematopoietic Malignancies (SJFAMILY-HM) ([phs001738](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001738.v1.p1))
- Gabriella Miller Kids First Pediatric Research Program in Genetics at the Intersection of Childhood Cancer and Birth Defects ([phs001846](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001846.v1.p1))
- Gabriella Miller Kids First Pediatric Research Program in Novel Cancer Susceptibility in Families (from BASIC3) ([phs001878](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001878))
- Gabriella Miller Kids First Pediatric Research Program in Germline and Somatic Variants in Myeloid Malignancies in Children ([phs002187](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002187.v1.p1))
- CCDI Pediatric In Vivo Testing Program - Sarcomas and other Solid Tumors ([phs002322](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002322.v2.p1))
- Texas Pediatric Patient Derived Xenograft ([phs003215](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs003215.v1.p1))

#### Updated Datasets

- Childhood Cancer Survivor Study (CCSS) ([phs001327](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001327.v2.p1))
- Human Tumor Atlas Network (HTAN) ([phs002371](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002371.v6.p1))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))
- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))

### General Application Updates

#### Explore Page Enhancements

- Facet Panel Redesign
  - Introduced a new fixed “kick-out” facet panel to reduce vertical scrolling.
  - Selecting a data category opens its facets in a horizontal panel, where individual facets can be expanded or collapsed
- Table View Improvements
  - Reorganized table tabs, moving the Genetic Analysis tab closer to the Diagnosis tab.
  - Added the ability to customize visible table columns:
    - Users can toggle columns on or off via a checkbox list.
    - Required columns are clearly marked and cannot be disabled.

#### Cohort Selector Enhancements

- Copy Cohort Functionality
  - Users can now duplicate an existing cohort and modify it by adding or removing participants across studies.
  - Copied cohorts retain the same participants, description, and name, with “(Copy X)”, with X being the duplicate number, appended to cohort name.
  - A maximum of 20 cohorts is enforced:
    - The copy option is disabled when the limit is reached, with an explanatory tooltip.
- Live CPI Synonym Retrieval
  - Implemented live API calls to retrieve synonyms directly from CPI, eliminating the need for re-ingestion.

#### Cohort Analyzer Improvements

- Kaplan–Meier Survival Analysis
  - Added Kaplan–Meier survival plots and risk tables to compare survival outcomes across cohorts. Risk tables display the number of participants at risk over time, improving interpretability of survival trends.
  - Supports comparisons based on genomic alterations, treatments, and disease subtypes.

| Property | Value |
| --- | --- |
| id | c3dc_release_02042026 |
| version | v1.8.0 |
| releaseNumber | 8 |
| slug | Expanded datasets, customizable tables, and survival analysis |
| releaseType | app & data |


# C3DC Release 7 (version 1.7.0)

### October 22, 2025 | Release Notes

This release introduces key enhancements to the C3DC application, improving data exploration, cohort management, Cohort Analyzer and updates to data model to better support pediatric cancer research.

### Data Updates

#### New Datasets

- Childhood Cancer Survivor Study ([phs001327](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs001327.v2.p1/#study))
- Gabriella Miller Kids First Pediatric Research Program in Pediatric T-Cell Acute Lymphoblastic Leukemia ([phs002276](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002276.v4.p1/#study))
- Feasibility and Clinical Utility of Whole Genome Profiling in Pediatric and Young Adult Cancers ([phs002620](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002620.v1.p1/#study))
- NCI-COG Pediatric MATCH Precision Medicine Clinical Trial ([phs002883](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002883.v1.p1/#study))
- Clonal evolution during metastatic spread in high-risk neuroblastoma ([phs003111](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003111.v1.p1/#study))
- CCDI Pediatric In Vivo Testing Program - Pediatric In Vivo Testing Program - Sarcoma, Kidney, and Liver Cancers ([phs003160](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003160.v1.p1/#study))
- CCDI Pediatric In Vivo Testing Program - Sarcomas and other Solid Tumors ([phs003161](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003161.v1.p1/#study))

#### Updated Datasets

- TARGET: Acute Lymphoblastic Leukemia (ALL) Expansion Phase 2 ([phs000464](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000464.v23.p8/#study))
- UCSF Database for the Advancement of JMML - Integration of Metadata with Omic Data ([phs002504](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002504.v3.p2/#study))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))
- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))

### General Application Updates

#### Explore Page Enhancements

- User Guide Button: A new “Explore the C3DC User Guide” button offers quick access to the manual, including detailed feature explanations, step-by-step instructions, and use cases to help users navigate the system more effectively.
- Genetic Analysis Facet: A Genetic Analysis category has been added to both the facet and table tabs for easier filtering and exploration.
- Improved Visualizations
  - User can now toggle between pie charts and histograms for each visualization.
  - Download individual visualizations as PNG files for reporting and presentations.

#### Cohort Selector Enhancements

- Explore in CCDI Hub: Users can now export cohorts of up to 4,000 participants per cohort to the CCDI Hub with pre-filtered data (previously limited to 600 participants).
- Updated JSON Output: JSON downloads for Cohort Selector now include CPI synonym values for improved consistency.

#### Cohort Analyzer Improvements

- Add Example Cohort: A new button allows users to load an example Venn diagram with sample data from three cohorts to explore the tool’s capabilities.
- Histogram: The Cohort Analyzer supports comparison of up to three cohorts, displaying their intersections in an interactive Venn diagram, with new corresponding feature to display histograms and data table.
  - Default Visual Summaries: Histograms for Sex at Birth and Race appear by default.
  - Users can include additional histograms for Treatment Type and Treatment Outcome by selecting the checkboxes.
  - User are able to switch histograms view between raw counts and relative frequency.
  - Download buttons are available for users to download both Venn diagram and histograms in PNG format.
- Updated JSON Output: Cohort Analyzer JSON downloads now also include CPI synonym values.

| Property | Value |
| --- | --- |
| id | c3dc_release_10222025 |
| version | v1.7.0 |
| releaseNumber | 7 |
| slug | New datasets, downloadable visualizations, and enhanced cohort comparisons |
| releaseType | app & data |


# C3DC Release 6 (version 1.6.0)

### June 18, 2025 | Release Notes

This release introduces key enhancements to the C3DC application, improving data exploration, cohort management, and data model transparency to better support pediatric cancer research.

### Data Updates

#### New Datasets

- TARGET: Acute Lymphoblastic Leukemia (ALL) Pilot Phase 1 ([phs000463](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000463.v23.p8/#study))
- TARGET: Acute Lymphoblastic Leukemia (ALL) Expansion Phase 2 ([phs000464](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000464.v23.p8/#study))
- TARGET: Acute Myeloid Leukemia (AML) ([phs000465](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000465.v23.p8/#study))
- CCDI Pediatric In Vivo Testing Program - Neuroblastoma ([phs003163](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003163.v1.p1/#study))

#### Updated Datasets

- UCSF Database for the Advancement of JMML - Integration of Metadata with Omic Data ([phs002504](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002504.v3.p2/#study))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))
- Comprehensive Genomic Sequencing of Pediatric Cancer Cases (CMRI/KUCC) ([phs002529](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002529.v2.p1/#study))
- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))

### General Application Updates

#### Explore Page Enhancements

- **Improved Participant Set Upload**: Under the Demographic > Upload Participant Set section, users can search for participants and discover synonym mappings to the CPI.
- **CCDI Participant Index (CPI)**: Participants with records mapped across studies via the CPI now have a visual indicator, hover tooltip, and popup table summarizing their linked data.
- **Sharable Query URLs**: Users can now share their Explore page filters and results via auto-generated URLs. This supports collaboration by preserving selected facets for others to access.

#### Cohort Selector Enhancements

- **Create New Cohorts**: Flexible Participant Selection: This new option allows users to include either all participants (up to 4,000 participants) in a filtered view of the C3DC Explore Dashboard or only a selected subset when creating or refining cohorts.
- Improved View of All Cohorts link out buttons
  - Cohort Analyzer Access: Navigate directly to the Cohort Analyzer from the cohort list.
  - Export to CCDI Hub: Export cohorts (up to 600 participants) that open in the CCDI Hub with pre-filtered data based on selected participants.

#### Cohort Analyzer Improvements

- **Explore Dashboard Export**: Export your analysis into a pre-filtered view within the Explore Dashboard for streamlined review and exploration.
- **Export to CCDI Hub**: This feature is also accessible from within the Cohort Analyzer for further exploration in the Hub environment.

### Data Model Navigator

The C3DC Data Model can now be interactively browsed within the newly released C3DC Data Model Navigator, available at the ‘Data Model’ link at the top of the C3DC application page. The Data Model Navigator allows users to browse node entities, view node properties and metadata, and download node metadata templates within an interactive user interface.

| Property | Value |
| --- | --- |
| id | c3dc_release_06182025 |
| version | v1.6.0 |
| releaseNumber | 6 |
| slug | Expanded study data, participant mapping, and an interactive Data Model Navigator |
| releaseType | app & data |


# C3DC Release 5 (version 1.4.0)

### March 5, 2025 | Release Notes

The March release brings key enhancements to the C3DC application, including new datasets, updates to existing datasets, and the introduction of the Cohort Analyzer. These updates improve data exploration and enhance the user experience.

### Data Updates

This release includes the addition of 2 new datasets, updates to existing one, and the temporary removal of two, ensuring the latest information is available for research and exploration:

#### New Datasets

- TARGET: Cancer Model Systems (MDLS): Cell Lines and Xenografts (including PPTP) ([phs000469](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000469.v23.p8/#study))
- TARGET: Osteosarcoma (OS) ([phs000468](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000468.v23.p8/#study))

#### Updated Datasets

- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))

#### Temporarily Removed Datasets

- Clonal evolution during metastatic spread in high-risk neuroblastoma ([phs003111](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003111.v1.p1/#study))
- Feasibility and Clinical Utility of Whole Genome Profiling in Pediatric and Young Adult Cancers ([phs002620](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002620.v1.p1/#study))

### General Application Updates

This release introduces significant updates to the user interface and underlying data model for enhanced search and analysis capabilities.

- Data Model Enhancements
  - New properties added to support genetic analysis, data organization, and usability

    `genetic_analysis`:


    - Props:
      - `genetic_analysis_id`
      - `gene_symbol`
      - `transcript`
      - `age_at_genetic_analysis`
      - `genomic_source_category`
      - `reported_significance`
      - `reported_significance_system`
      - `hgvs_coding`
      - `hgvs_protein`
      - `hgvs_genome`
      - `allelic_ratio`
      - `vaf_numeric`
      - `alteration`
      - `dna_index_numeric`
      - `iscn`
      - `status`
      - `second_gene_symbol`
  - Updated permissible values to better align with research needs.
- Cohort Selector Improvements
  - Users can now create and manage up to 20 cohorts (previously 10).
- New Feature: Cohort Analyzer
  - Compare up to three cohorts using an interactive Venn diagram and data table.
  - Select multiple properties (Participant ID, Diagnosis, Treatment) for comparison.
  - Export results, including the data table and Venn diagram, for further analysis or integration into other platforms.
  - Apply advanced filters (diagnosis, treatment subcategories) for deeper analysis.

### Support & Inquiries

For additional support or questions, contact the Childhood Cancer Data Initiative at [NCIChildhoodCancerDataInitiative@mail.nih.gov](mailto:NCIChildhoodCancerDataInitiative@mail.nih.gov).

| Property | Value |
| --- | --- |
| id | c3dc_release_03052025 |
| version | v1.4.0 |
| releaseNumber | 5 |
| slug | New TARGET datasets, genetic analysis properties, and the Cohort Analyzer |
| releaseType | app & data |


# C3DC Release 4

### November 7, 2024 | Release Notes

The November release introduces several enhancements to the C3DC application, including the addition of new datasets, updates to existing datasets, and the introduction of a key new feature called the Cohort Selector. These updates are designed to optimize data exploration, enhance user experience.

### Data Updates

This release includes updates to 3 existing datasets and the addition of 3 new ones, ensuring the latest information is available for research and exploration:

#### New Datasets

- Identification and Targeting of Treatment Resistant Progenitor Populations in T-cell Acute Lymphoblastic Leukemia ([phs003432](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003432.v1.p1/#study))
- Single-Cell Atlas of NF1 Nerve Sheath Tumors ([phs003519](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003519.v1.p1/#study))
- TARGET: Kidney, Clear Cell Sarcoma of the Kidney (CCSK) ([phs000466](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs000466.v23.p8/#study))

#### Updated Datasets

- UCSF Database for the Advancement of JMML - Integration of Metadata with Omic Data ([phs002504](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002504.v3.p2/#study))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))
- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))

### General Application Updates

This release introduces significant updates to the user interface and underlying data model for enhanced search and analysis capabilities.

- Facet Search Reorganization: The Ethnicity widget has been removed. A new Treatment Type widget allowing users to filter participants based on treatment data.
- New Nodes Added: Additional nodes for treatment, treatment response, and survival have been integrated into the C3DC Harmonized Data Model, enabling more refined search and analysis. These nodes come with updated permissible values to support research needs.
- Cohort Selector (New Key Feature): The new Cohort Selector feature enables users to create and manage up to 10 cohorts. This feature offers flexibility to researchers, allowing them to create cohort groups according to their specific requirements. Users can do the following:
  - Create New Cohort: Select participant IDs from the facet search and create a new cohort. Users can name and describe the cohort for easy reference.
  - Add to Existing Cohort: Add participants to existing cohorts or remove them. Entire cohorts can also be deleted as needed.
  - View All Cohorts: View a list of all created cohorts, making it easier to manage and analyze groups.
- New Feature: Announcements Page: The Announcements Page is a new addition to the application. Located under the "About" section, this page highlights new datasets, version updates, and relevant news. Content on this page is searchable via a global search function, ensuring users can quickly find updates and release information.

### Additional Support and Inquiries

Users requiring any additional support of with any questions about the C3DC can contact the Childhood Cancer Data Initiative at [NCIChildhoodCancerDataInitiative@mail.nih.gov](mailto:NCIChildhoodCancerDataInitiative@mail.nih.gov). Please include a name and a reference to the C3DC with the submitted inquiry.

| Property | Value |
| --- | --- |
| id | c3dc_release_11072024 |
| releaseNumber | 4 |
| slug | New datasets, treatment filters, and the Cohort Selector |
| releaseType | app & data |


# C3DC Release 3

### July 31, 2024 | Release Notes

This release contains harmonized data from:

#### New Datasets

- CCDI Pediatric In Vivo Testing Program – Leukemia ([phs003164](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs003164.v1.p1))
- TARGET: Kidney, Rhabdoid Tumor (RT) ([phs000470](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000470.v23.p8))
- TARGET: Kidney, Wilms Tumor (WT) ([phs000471](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000471.v23.p8))
- Genomic sequencing of Pediatric Rhabdomyosarcoma ([phs000720](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000720.v4.p1))
- Human Tumor Atlas Network (HTAN) ([phs002371](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002371.v6.p1))
- Enhancement of Data Sharing in Pediatric, Adolescent and Young Adult Cancers ([phs002431](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002431.v1.p1))
- Integrating Longitudinal Clinical, Sociodemographic and Genomic Data into the NCCR ([phs002677](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002677.v1.p1))

#### Updated Datasets

- TARGET Neuroblastoma ([phs000467](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000467.v23.p8))
- Pediatric Preclinical Testing Consortium PPTC ([phs001437](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001437.v2.p1))
- Genomic Analysis in Pediatric Malignancies ([phs002430](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002430.v1.p1))
- UCSF Database for the Advancement of JMML - Integration of Metadata with "Omic" Data ([phs002504](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002504.v1.p1))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))
- OncoKids - NGS Panel for Pediatric Malignancies ([phs002518](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002518.v1.p1))
- Comprehensive Genomic Sequencing of Pediatric Cancer Cases (CMRI/KUCC) ([phs002529](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002529.v2.p1/#study))
- NCI CCSG CCDI Supplement Additional Genomic Submission ([phs002599](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002599.v1.p1))
- Feasibility and Clinical Utility of Whole Genome Profiling in Pediatric and Young Adult Cancers ([phs002620](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002620.v1.p1/#study))
- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))
- Clonal evolution during metastatic spread in high-risk neuroblastoma ([phs003111](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003111.v1.p1/#study))

#### Home Page (Update)

Showcases data statistics and allows navigation to pages such as Explore and About on the C3DC site.

#### Explore Page (Update)

Enables investigation of datasets and participant properties using faceted searching. The page includes real-time charts and tables reflecting faceted search results, all based on the newly created C3DC Data Model refining diagnosis classifications.

- Visualizations: C3DC offers visualizations for six different data elements:
  - Race
  - Ethnicity
  - Sex at Birth
  - Diagnosis
  - Anatomic Site
  - Age at Diagnosis (years)
- Data Table: The data table presents information across four unique tabs with a tooltip with a short description:
  - Participants
  - Diagnosis
  - Survival
  - Studies

#### Studies Page (New)

Users can explore the available study data sets and display counts of participants and diagnoses. By clicking on the dbGaP accession, users can access a more comprehensive study description. Each study includes the following components:

- Hyperlink: dbGaP accession taking the user to a Studies Detail page

#### Studies Detail Page (New)

where users can find high-level information about:

- Description: Contains the study abstract and outlined objectives.
- Statistics Count:
  - Participants
  - Survival Records
  - Diagnoses
  - Anatomic Sites

#### Note: Availability of Source Data

Currently, source data is only available for open access data ([phs000467](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000467.v23.p8), [phs000470](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000470.v23.p8), and [phs000471](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000471.v23.p8)). To obtain other CCDI data, please visit the CCDI Data Hub.

#### Data Model Page (New)

Introducing the C3DC Harmonized Data Model! This model unites childhood cancer studies, focusing on key data elements like participant diagnosis. Developed collaboratively with esteemed partners, it establishes standard terms for pediatric cancer research, guiding researchers and enhancing data interoperability.

#### Resources Page (New)

Explore the C3DC Resources Page for data modeling, harmonization scripts, CCDI Hub access, GDC Data Portal, and caDSR.

#### About Page (Update)

The About Page describes CCDI and C3DC and includes a drop-down option to download Release Notes and the User Guide which is a new functionality in this release. The content on the About Page is searchable through a global search feature.

| Property | Value |
| --- | --- |
| id | c3dc_release_07312024 |
| releaseNumber | 3 |
| slug | Expanded datasets, study detail pages, and new research resources |
| releaseType | app & data |


# C3DC Release 2

### April 28, 2024 | Release Notes

This release contains harmonized data from:

- TARGET Neuroblastoma ([phs000467](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000467.v23.p8))
- Pediatric Preclinical Testing Consortium PPTC ([phs001437](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001437.v2.p1))
- Genomic Analysis in Pediatric Malignancies ([phs002430](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002430.v1.p1))
- Molecular Characterization across Pediatric Brain Tumors and Other Solid and Hematologic Malignancies for Research, Diagnostic, and Precision Medicine ([phs002517](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002517.v4.p2/#study))
- OncoKids - NGS Panel for Pediatric Malignancies ([phs002518](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002518.v1.p1))
- UCSF Database for the Advancement of JMML - Integration of Metadata with "Omic" Data ([phs002504](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002504.v1.p1))
- Comprehensive Genomic Sequencing of Pediatric Cancer Cases (CMRI/KUCC) ([phs002529](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002529.v2.p1/#study))
- NCI CCSG CCDI Supplement Additional Genomic Submission ([phs002599](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs002599.v1.p1))
- Feasibility and Clinical Utility of Whole Genome Profiling in Pediatric and Young Adult Cancers ([phs002620](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002620.v1.p1/#study))
- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))
- Clonal evolution during metastatic spread in high-risk neuroblastoma ([phs003111](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs003111.v1.p1/#study))

### Features

#### Home Page

Showcases data statistics and provides links to all pages on the C3DC site.

#### Explore Page

Enables investigation of datasets and participant properties using faceted searching. The page includes real-time charts and tables reflecting faceted search results, all based on the newly created C3DC Data Model refining diagnosis classifications.

#### Data Visualization

C3DC offer data visualizations for six different data elements:

1. Study
2. Diagnosis
3. Age at Diagnosis (years)
4. Race
5. Ethnicity
6. Anatomic Site

#### Data Table

The data table presents information across four unique tabs:

1. Participants
2. Diagnosis
3. Survival
4. Studies

#### About Page

Describes CCDI, C3DC, and various resources useful to C3DC users. The About page content is searchable through a global search feature.

| Property | Value |
| --- | --- |
| id | c3dc_release_04282024 |
| releaseNumber | 2 |
| slug | Harmonized data from 11 studies with interactive exploration |
| releaseType | app & data |


# C3DC Release 1 (version 1.0)

### February 29, 2024 | Release Notes

### Data Updates

The initial release of C3DC includes two datasets:

- Molecular Characterization Initiative ([phs002790](https://dbgap.ncbi.nlm.nih.gov/beta/study/phs002790.v9.p3/#study))
- TARGET Neuroblastoma ([phs000467](https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs000467.v23.p8))

### General Application Updates

#### Home Page

Showcases data statistics and provides links to all pages on the C3DC site.

#### Explore Page

Enables investigation of datasets and participant properties using faceted searching. The page includes real-time charts and tables reflecting faceted search results, all based on the newly created C3DC Data Model refining diagnosis classifications.

The data visualizations display six different data elements:

1. Study
2. Diagnosis (ICD-O)
3. Age at Diagnosis (years)
4. Race
5. Ethnicity
6. Anatomic Site

The data table presents information across four unique tabs:

1. Participants
2. Diagnosis
3. Survival
4. Studies

#### About Page

Describes CCDI, C3DC, and various resources useful to C3DC users. The About page content is searchable through a global search feature.

| Property | Value |
| --- | --- |
| id | c3dc_release_02292024 |
| version | v1.0 |
| releaseNumber | 1 |
| slug | Introducing C3DC with harmonized childhood cancer data and interactive discovery |
| releaseType | app & data |
