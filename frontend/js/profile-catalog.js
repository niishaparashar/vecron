// Shared, local profile catalogue. No third-party service or profile data is sent
// to a search provider. Categories make the catalogue easy to extend.
const profileSkills = [...new Set(`
Python|JavaScript|TypeScript|Java|C++|C#|HTML|CSS|React|Angular|Vue.js|Node.js|SQL|PostgreSQL|MongoDB|Git|Docker|AWS|Machine Learning|Data Analysis|Pandas|Power BI|UI/UX Design|Figma|Communication|Project Management
Go|Rust|C|Kotlin|Swift|Ruby|PHP|Scala|R|MATLAB|Julia|Perl|Lua|Dart|Objective-C|Assembly|Bash|PowerShell|Shell Scripting|Groovy|Elixir|Erlang|Haskell|Clojure|F#|OCaml|Fortran|COBOL|Visual Basic|VBA|Solidity|WebAssembly|Zig|Nim|Crystal|ABAP|SAS|Apex|PL/SQL|T-SQL
Django|Django REST Framework|FastAPI|Flask|Spring Boot|Spring Framework|ASP.NET Core|.NET|Express.js|NestJS|Next.js|Nuxt.js|Svelte|SvelteKit|SolidJS|Remix|Astro|Gatsby|Rails|Laravel|Symfony|Phoenix|Gin|Fiber|Echo|Actix|Axum|Rocket|GraphQL|REST APIs|gRPC|WebSockets|JSON|XML|OpenAPI|Swagger|OAuth|OpenID Connect|JWT|Microservices|API Design|API Integration|Event-Driven Architecture|Distributed Systems|System Design|Software Architecture|Domain-Driven Design|Design Patterns|Data Structures|Algorithms|Object-Oriented Programming|Functional Programming|Concurrency|Multithreading|TCP/IP|HTTP|HTTPS|DNS
Tailwind CSS|Bootstrap|Material UI|Chakra UI|Ant Design|Sass|Less|CSS Grid|Flexbox|Web Accessibility|Responsive Design|Redux|Zustand|MobX|React Query|RxJS|jQuery|Vite|Webpack|Babel|ESLint|Prettier|npm|Yarn|pnpm|Storybook|Web Performance|Progressive Web Apps|Service Workers|Three.js|D3.js|Canvas|SVG|WebGL|Flutter|React Native|Android|iOS|Jetpack Compose|SwiftUI|Xamarin|Ionic|Capacitor|Unity|Unreal Engine|Game Development
MySQL|MariaDB|SQLite|Oracle Database|Microsoft SQL Server|Redis|Memcached|Cassandra|DynamoDB|CouchDB|Couchbase|Neo4j|Elasticsearch|OpenSearch|Solr|Snowflake|BigQuery|Redshift|ClickHouse|DuckDB|TimescaleDB|InfluxDB|Supabase|Firebase|Firestore|Cosmos DB|Database Design|Database Administration|Database Optimization|Query Optimization|Data Modeling|Normalization|Indexing|SQL Joins|Stored Procedures|ETL|ELT|Data Warehousing|Data Lakes|Lakehouse|Apache Spark|PySpark|Apache Kafka|Kafka Streams|Apache Flink|Apache Airflow|Dagster|Prefect|dbt|Apache Beam|Hadoop|Hive|HBase|Apache NiFi|Apache Iceberg|Delta Lake|Hudi|Databricks|Data Engineering|Data Pipelines|Data Governance|Data Quality|Data Migration|Data Integration|Data Architecture|Data Visualization
NumPy|SciPy|Scikit-learn|TensorFlow|Keras|PyTorch|JAX|XGBoost|LightGBM|CatBoost|Hugging Face|Transformers|Deep Learning|Neural Networks|Natural Language Processing|Computer Vision|Generative AI|Large Language Models|Prompt Engineering|Retrieval-Augmented Generation|LangChain|LlamaIndex|Vector Databases|Pinecone|Weaviate|Qdrant|Chroma|FAISS|OpenCV|YOLO|spaCy|NLTK|Reinforcement Learning|Recommendation Systems|Time Series Analysis|Forecasting|Regression|Classification|Clustering|Feature Engineering|Model Evaluation|Model Deployment|MLOps|MLflow|Kubeflow|ONNX|Jupyter|Statistics|Probability|Linear Algebra|Calculus|Optimization|A/B Testing|Experiment Design|Hypothesis Testing|Business Intelligence|Tableau|Looker|Looker Studio|Qlik Sense|Excel|Google Sheets|Microsoft Access|Matplotlib|Seaborn|Plotly|Data Mining|Statistical Modeling|Predictive Analytics|Prescriptive Analytics
Linux|Unix|Windows Server|macOS|Ubuntu|Debian|Red Hat|Kubernetes|Helm|Terraform|Ansible|Pulumi|CloudFormation|AWS EC2|AWS S3|AWS Lambda|AWS RDS|AWS EKS|AWS ECS|AWS IAM|AWS CloudWatch|AWS Route 53|Google Cloud|Microsoft Azure|Azure DevOps|Azure Functions|Google Kubernetes Engine|Oracle Cloud Infrastructure|DigitalOcean|Vercel|Netlify|Render|Cloudflare|CI/CD|GitHub Actions|GitLab CI|Jenkins|CircleCI|Argo CD|Flux CD|Docker Compose|Podman|Containerization|DevOps|Site Reliability Engineering|Cloud Computing|Infrastructure as Code|Serverless|Networking|Load Balancing|Nginx|Apache HTTP Server|HAProxy|Prometheus|Grafana|OpenTelemetry|Datadog|New Relic|Splunk|ELK Stack|Logging|Monitoring|Observability|Incident Response|Disaster Recovery|Performance Tuning|High Availability|Cost Optimization|FinOps|Virtualization|VMware|Vagrant
Cybersecurity|Information Security|Network Security|Application Security|Cloud Security|Security Operations|Penetration Testing|Vulnerability Assessment|Threat Modeling|Threat Intelligence|Digital Forensics|SIEM|SOC|OWASP|Secure Coding|Cryptography|Public Key Infrastructure|Identity and Access Management|Zero Trust|Risk Assessment|Compliance|ISO 27001|GDPR|SOC 2|NIST|Firewall Management|VPN|Wireshark|Burp Suite|Nmap|Kali Linux|Endpoint Security|Security Auditing|Software Testing|Unit Testing|Integration Testing|End-to-End Testing|Regression Testing|Test Automation|Manual Testing|Quality Assurance|Test-Driven Development|Behavior-Driven Development|pytest|unittest|JUnit|Mockito|Jest|Vitest|Mocha|Cypress|Playwright|Selenium|Postman|Insomnia|JMeter|Locust|k6|Load Testing|Accessibility Testing|Debugging|Code Review
Product Management|Product Strategy|Product Roadmaps|Product Analytics|User Research|User Interviews|Usability Testing|Wireframing|Prototyping|Interaction Design|Visual Design|Graphic Design|Design Systems|Information Architecture|Adobe Photoshop|Adobe Illustrator|Adobe InDesign|Adobe XD|After Effects|Premiere Pro|Canva|Sketch|InVision|Blender|AutoCAD|Revit|SolidWorks|Fusion 360|3D Modeling|Motion Graphics|Animation|Video Editing|Photography|Illustration|Typography|Brand Design|Content Design|UX Writing|Accessibility Design
Digital Marketing|SEO|SEM|Google Ads|Meta Ads|Social Media Marketing|Content Marketing|Email Marketing|Marketing Automation|Marketing Analytics|Google Analytics|Google Tag Manager|Copywriting|Content Writing|Technical Writing|Creative Writing|Editing|Proofreading|Brand Management|Brand Strategy|Market Research|Growth Marketing|Performance Marketing|Affiliate Marketing|Campaign Management|Public Relations|Corporate Communications|Community Management|Event Management|CRM|Salesforce|HubSpot|Lead Generation|Business Development|Sales|B2B Sales|B2C Sales|Account Management|Customer Success|Customer Support|Negotiation|Presentation Skills|Public Speaking|Stakeholder Management|Relationship Management
Agile|Scrum|Kanban|Jira|Confluence|Notion|Asana|Trello|Microsoft Project|Requirements Gathering|Business Analysis|Process Improvement|Change Management|Risk Management|Resource Planning|Operations Management|Supply Chain Management|Logistics|Inventory Management|Procurement|Vendor Management|Six Sigma|Lean Management|Strategic Planning|Business Strategy|Management Consulting|Entrepreneurship|Financial Modeling|Financial Analysis|Accounting|Bookkeeping|Budgeting|Auditing|Taxation|Financial Reporting|Corporate Finance|Investment Analysis|Valuation|Risk Analytics|QuickBooks|Tally|SAP|SAP ERP|SAP FICO|Oracle ERP|ERP|Microsoft Dynamics|Human Resources|Talent Acquisition|Recruitment|Interviewing|Employee Relations|Learning and Development|People Analytics|Training|Coaching|Mentoring|Leadership|Teamwork|Problem Solving|Critical Thinking|Time Management|Decision Making|Adaptability|Collaboration|Conflict Resolution|Emotional Intelligence|Research|Documentation|Attention to Detail
Embedded Systems|Internet of Things|Arduino|Raspberry Pi|ESP32|Microcontrollers|FreeRTOS|RTOS|Firmware Development|PCB Design|Electronics|Digital Electronics|Analog Electronics|VHDL|Verilog|SystemVerilog|FPGA|Digital Signal Processing|Robotics|ROS|Control Systems|PLC Programming|SCADA|MATLAB Simulink|Mechanical Engineering|Electrical Engineering|Civil Engineering|CAD|CAM|CNC|GIS|ArcGIS|QGIS|Remote Sensing|Bioinformatics|Biotechnology|Laboratory Techniques|Clinical Research|Medical Coding|Healthcare Analytics|Pharmacovigilance|Teaching|Curriculum Development|Instructional Design|Translation|Localization|Legal Research|Contract Management|Technical Support|IT Support|Help Desk|ServiceNow|ITIL|Network Administration|Systems Administration|IT Asset Management|Blockchain|Ethereum|Smart Contracts|Web3|IPFS|Quantum Computing
`.trim().split(/[|\n]/).map(s => s.trim()).filter(Boolean))];
const profileCountryCodes = "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW".split(" ");
const profileCountryNames = new Intl.DisplayNames(["en"], {type:"region"});
const profileCountries = ["Anywhere", "Remote", ...profileCountryCodes.map(code => profileCountryNames.of(code)).sort((a,b) => a.localeCompare(b))];
const profileCountryAliases = {
  "uk": "United Kingdom", "u.k.": "United Kingdom", "great britain": "United Kingdom", "britain": "United Kingdom",
  "us": "United States", "usa": "United States", "u.s.": "United States", "u.s.a.": "United States",
  "uae": "United Arab Emirates", "u.a.e.": "United Arab Emirates", "south korea": "South Korea",
  "czech republic": "Czechia", "turkey": "Türkiye", "vietnam": "Vietnam"
};
const profileSearchKey = value => String(value).trim().normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
function profileLocationValue(value) {
  const exact = profileSearchKey(value);
  return profileCountryAliases[exact] || profileCountries.find(country => profileSearchKey(country) === exact) || value.trim() || "Anywhere";
}
function profileMatches(items, query) {
  const q = profileSearchKey(query);
  if (!q) return items;
  return items.filter(item => profileSearchKey(item).includes(q))
    .sort((a,b) => Number(!profileSearchKey(a).startsWith(q)) - Number(!profileSearchKey(b).startsWith(q)));
}
function setupSkillPicker(input, options, chosen, state) {
  if (!input || !options || !chosen) return null;
  const button = (label, cls, action) => {
    const el = document.createElement("button");
    el.type = "button";
    el.className = cls;
    el.textContent = label;
    el.addEventListener("click", action);
    return el;
  };
  function add(skill) {
    if (![...state].some(s => profileSearchKey(s) === profileSearchKey(skill))) state.add(skill);
    input.value = "";
    render();
    input.focus();
  }
  function render() {
    const selected = new Set([...state].map(profileSearchKey));
    const available = profileMatches(profileSkills.filter(s => !selected.has(profileSearchKey(s))), input.value);
    options.replaceChildren(...available.slice(0, 40).map(skill => button(skill, "skill-option", () => add(skill))));
    const query = input.value.trim();
    if (query && query.length <= 100 && !query.includes(",") && !selected.has(profileSearchKey(query)) &&
        !profileSkills.some(s => profileSearchKey(s) === profileSearchKey(query))) {
      options.append(button("Add custom skill: " + query, "skill-option", () => add(query)));
    }
    if (available.length > 40 || !available.length) {
      const hint = document.createElement("small");
      hint.className = "picker-hint";
      hint.textContent = available.length ? `Showing 40 of ${available.length} matching skills. Type to narrow results.` : "No catalogue matches.";
      options.append(hint);
    }
    chosen.replaceChildren(...[...state].map(skill => {
      const el = button(skill + " ×", "selected-skill", () => {state.delete(skill); render(); input.focus();});
      el.setAttribute("aria-label", "Remove " + skill);
      return el;
    }));
  }
  input.addEventListener("input", render);
  input.addEventListener("keydown", event => {
    if (event.key === "Enter") {
      event.preventDefault();
      const first = options.querySelector("button");
      if (first) first.click();
    } else if (event.key === "ArrowDown") {
      const first = options.querySelector("button");
      if (first) { event.preventDefault(); first.focus(); }
    }
  });
  render();
  return render;
}
function setupCountryPicker(input) {
  if (!input) return;
  const wrapper = document.createElement("div");
  wrapper.className = "country-picker";
  input.before(wrapper);
  wrapper.append(input);
  const list = document.createElement("div");
  list.className = "country-options";
  list.hidden = true;
  wrapper.append(list);
  input.autocomplete = "off";
  input.setAttribute("aria-expanded", "false");
  function close() { list.hidden = true; input.setAttribute("aria-expanded", "false"); }
  function render() {
    const query = profileSearchKey(input.value);
    const alias = profileCountryAliases[query];
    const matches = [...new Set([...(alias ? [alias] : []), ...profileMatches(profileCountries, input.value)])];
    list.replaceChildren(...matches.map(country => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = country;
      button.className = "country-option";
      button.addEventListener("click", () => {input.value = country; close();});
      return button;
    }));
    if (!matches.length) {
      const hint = document.createElement("small");
      hint.className = "picker-hint";
      hint.textContent = "No country matches. You can keep a custom city or location.";
      list.append(hint);
    }
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }
  input.addEventListener("input", render);
  input.addEventListener("focus", () => { input.select(); render(); });
  input.addEventListener("keydown", event => {
    if (event.key === "Escape") close();
    else if (event.key === "ArrowDown" && !list.hidden) {
      const first = list.querySelector("button");
      if (first) { event.preventDefault(); first.focus(); }
    } else if (event.key === "Enter" && !list.hidden) {
      event.preventDefault();
      const first = list.querySelector("button");
      if (first) first.click(); else close();
    }
  });
  wrapper.addEventListener("focusout", event => { if (!wrapper.contains(event.relatedTarget)) close(); });
  document.addEventListener("pointerdown", event => { if (!wrapper.contains(event.target)) close(); });
}
