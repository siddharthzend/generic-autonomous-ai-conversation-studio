# Jenkins deployment

The `Jenkinsfile` runs PR validation and deploys only after a merged `main`
revision is checked out.

## Jenkins host

Install Jenkins on a separate Linux host. Do not run the controller on the
current 1 GB application EC2 instance. The host needs Git, Java 17+, Docker,
and a Jenkins user allowed to use `/var/run/docker.sock`.

On a fresh Ubuntu Jenkins host, run:

```bash
sudo bash jenkins/bootstrap.sh
```

Allow TCP 8080 only from trusted IPs, or put Jenkins behind HTTPS. Do not
expose an unlocked Jenkins controller publicly.

## Plugins

- GitHub Branch Source
- Pipeline
- SSH Agent
- Credentials Binding
- Git

## GitHub job

1. Create a **Multibranch Pipeline** job.
2. Point it to this GitHub repository.
3. Build Configuration: **by Jenkinsfile**.
4. Add a GitHub webhook:
   `https://YOUR_JENKINS_HOST/github-webhook/`

In GitHub, enable branch protection for `main` and require the Jenkins branch
build to pass before merge. This prevents deployment of untested code.

## Credentials

Create these Jenkins credentials:

| Jenkins credential ID | Type | Value |
| --- | --- | --- |
| `ec2-ssh-key` | SSH Username with private key | EC2 user and PEM key |
| `ec2-host` | Secret text | `13.202.199.196` |
| `ec2-app-dir` | Secret text | `/home/ubuntu/agents-talking` |
| `ec2-repository` | Secret text | Repository clone URL |
| `google-api-key` | Secret text | Gemini API key |
| `daily-budget-usd` | Secret text | Daily limit, e.g. `10` |
| `session-budget-usd` | Secret text | Per-discussion limit, e.g. `2` |
| `max-discussions-per-user` | Secret text | Per-IP daily limit, e.g. `10` |
| `mysql-database` | Secret text | `agents_talking` |
| `mysql-user` | Secret text | MySQL application user |
| `mysql-password` | Secret text | MySQL application password |
| `mysql-root-password` | Secret text | MySQL root password |
| `admin-records-password` | Secret text | `/records` password |

## Branch behavior

- Feature branch and PR builds: tests, coverage, Docker build; no deploy.
- `develop` merge/build: tests, coverage, Docker build; no deploy.
- `master` merge promotion: tests, coverage, Docker build, then EC2 deployment.
- If tests or the Docker build fail, deployment never starts.

Pull request builds run tests and Docker build, but skip the EC2 deploy stage.
Only builds for `main` can deploy.
