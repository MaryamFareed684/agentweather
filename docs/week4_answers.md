\# Week 4 answers



\## 1. What is an agent? Which of my agents use an LLM?



An agent is a small program with one clear job. It looks at the state of the system, decides what to do, and does it. In my project there are 4 agents: Forecast, Alert, Report and Drift. Only two of them use an LLM: the Alert Agent and the Report Agent, and only to write text. The Forecast Agent and the Drift Agent are plain code, because they only need numbers and fixed rules, and code is faster, free and always gives the same answer.



\## 2. Why do rules decide the hazards and not the LLM?



A hazard decision must be correct and the same every time. With a rule, for example "AQI 151 or more is caution", I can explain every alert and test it. An LLM can give a different answer for the same input, can miss a hazard, or can invent one. So the rules decide what is dangerous, and the LLM only writes the message in simple words for each group (public, sensitive groups, outdoor workers). A validator checks that every number in the message comes from the real forecast, and if the LLM fails, a template message is used.



\## 3. What is the LangGraph state, and why is it saved?



The state is one shared dictionary that goes through the graph. Each node (agent) reads it and adds its results, for example the forecast, the alert, the report, the drift result and the list of errors. Edges decide the next step, and a conditional edge can skip a step (for example no report if the alert did not change, or stop if the data is stale). The state is saved in Hopsworks (`agent\_state`) after every run, because the next run is a new process that remembers nothing. It needs the last alert to know if an alert is new, the time of the last report, and the time of the last training request for the cooldown.



\## 4. Data drift and model drift



Data drift means the input data has changed compared to the past. Example: the AQI in the last 7 days is very different from the previous 28 days (KS distance 0.80 on 5 Dec). Model drift means the model's mistakes have become bigger. Example: the recent 7 day RMSE of the temperature forecast is much higher than the validation RMSE saved with the model. Data drift can happen without model drift, for example when the season changes but the model still copes. Model drift is the one that really hurts, but we can only see it later, when the real values arrive.



\## 5. Why does model drift need 24 hours?



My model forecasts 24 hours ahead. The real value for a forecast is known only after those 24 hours. So I cannot grade a forecast on the same day. I need at least 24 graded hours before the RMSE is stable enough to compare with the validation RMSE. Before that, one bad hour could look like drift.



\## 6. What happens if the drift threshold is too low? Why a cooldown?



If the threshold is too low, normal changes (weather changes naturally from week to week) look like drift. This gives false alarms and too many training runs, and people stop trusting the alerts. That is why I calibrated the thresholds on 53 weekly windows (95th percentile of normal weeks plus 0.05). The cooldown (24 hours) stops the same drift from sending a new alert and a new training request every hour. During the cooldown the event is only logged.

