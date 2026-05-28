# Criar Worker OCI Manualmente

## 1. Defina variaveis

```bash
export OCI_REGION="us-chicago-1"
export COMPARTMENT_OCID="<compartment-ocid>"
export PREFIX="hermes-worker"
export SSH_PUBLIC_KEY="$(cat ~/.ssh/hermes_trial.pub)"
```

## 2. Crie VCN

```bash
VCN_ID=$(oci network vcn create \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --display-name "$PREFIX-vcn" \
  --cidr-block "10.20.0.0/16" \
  --dns-label "hermes" \
  --query 'data.id' \
  --raw-output)
```

## 3. Crie internet gateway e route table

```bash
IGW_ID=$(oci network internet-gateway create \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --vcn-id "$VCN_ID" \
  --is-enabled true \
  --display-name "$PREFIX-igw" \
  --query 'data.id' \
  --raw-output)

RT_ID=$(oci network route-table create \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --vcn-id "$VCN_ID" \
  --display-name "$PREFIX-rt" \
  --route-rules "[{\"cidrBlock\":\"0.0.0.0/0\",\"networkEntityId\":\"$IGW_ID\"}]" \
  --query 'data.id' \
  --raw-output)
```

## 4. Crie security list para SSH

```bash
SL_ID=$(oci network security-list create \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --vcn-id "$VCN_ID" \
  --display-name "$PREFIX-sl" \
  --egress-security-rules '[{"destination":"0.0.0.0/0","protocol":"all"}]' \
  --ingress-security-rules '[{"source":"0.0.0.0/0","protocol":"6","tcpOptions":{"destinationPortRange":{"min":22,"max":22}}}]' \
  --query 'data.id' \
  --raw-output)
```

## 5. Crie subnet publica

```bash
SUBNET_ID=$(oci network subnet create \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --vcn-id "$VCN_ID" \
  --display-name "$PREFIX-subnet" \
  --cidr-block "10.20.10.0/24" \
  --route-table-id "$RT_ID" \
  --security-list-ids "[\"$SL_ID\"]" \
  --dns-label "public" \
  --query 'data.id' \
  --raw-output)
```

## 6. Selecione imagem Oracle Linux

```bash
IMAGE_ID=$(oci compute image list \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --operating-system "Oracle Linux" \
  --operating-system-version "9" \
  --sort-by TIMECREATED \
  --sort-order DESC \
  --query 'data[0].id' \
  --raw-output)
```

## 7. Crie a instancia

```bash
cat > /tmp/hermes-worker-cloud-init.yaml <<'EOF'
#cloud-config
package_update: true
package_upgrade: false
packages:
  - bash
  - curl
  - git
  - jq
  - openssh-server
  - python3
  - tar
  - unzip
runcmd:
  - [bash, -lc, "install -d -m 0700 -o opc -g opc /home/opc/hermes-tasks"]
  - [bash, -lc, "printf '%s\n' 'Hermes OCI worker ready' > /home/opc/hermes-tasks/README.txt"]
  - [bash, -lc, "chown opc:opc /home/opc/hermes-tasks/README.txt"]
EOF

AD=$(oci iam availability-domain list \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --query 'data[0].name' \
  --raw-output)

INSTANCE_ID=$(oci compute instance launch \
  --region "$OCI_REGION" \
  --compartment-id "$COMPARTMENT_OCID" \
  --availability-domain "$AD" \
  --display-name "$PREFIX-vm" \
  --shape "VM.Standard.E5.Flex" \
  --shape-config '{"ocpus":2,"memoryInGBs":16}' \
  --subnet-id "$SUBNET_ID" \
  --assign-public-ip true \
  --image-id "$IMAGE_ID" \
  --metadata "{\"ssh_authorized_keys\":\"$SSH_PUBLIC_KEY\",\"user_data\":\"$(base64 < /tmp/hermes-worker-cloud-init.yaml | tr -d '\n')\"}" \
  --query 'data.id' \
  --raw-output)
```

## 8. Configure alias SSH

```bash
PUBLIC_IP=$(oci compute instance list-vnics \
  --region "$OCI_REGION" \
  --instance-id "$INSTANCE_ID" \
  --query 'data[0]."public-ip"' \
  --raw-output)

cat >> "$HOME/.ssh/config" <<EOF
Host hermes-oci
  HostName $PUBLIC_IP
  User opc
  IdentityFile ~/.ssh/hermes_trial
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UpdateHostKeys no
EOF
```

## 9. Valide

```bash
ssh hermes-oci "mkdir -p ~/hermes-tasks && pwd"
hermes oci exec --alias hermes-oci -- "uname -a"
```
