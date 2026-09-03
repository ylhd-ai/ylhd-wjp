-- MySQL dump 10.13  Distrib 8.0.46, for Linux (x86_64)
--
-- Host: localhost    Database: damo
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `alembic_version`
--

DROP TABLE IF EXISTS `alembic_version`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `alembic_version` (
  `version_num` varchar(32) NOT NULL,
  PRIMARY KEY (`version_num`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `alembic_version`
--

LOCK TABLES `alembic_version` WRITE;
/*!40000 ALTER TABLE `alembic_version` DISABLE KEYS */;
INSERT INTO `alembic_version` VALUES ('016');
/*!40000 ALTER TABLE `alembic_version` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `allocation_snapshots`
--

DROP TABLE IF EXISTS `allocation_snapshots`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `allocation_snapshots` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `source` varchar(32) NOT NULL DEFAULT 'mock',
  `is_mock` tinyint(1) NOT NULL DEFAULT '1',
  `data_as_of` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `summary` json DEFAULT NULL,
  `created_by` int DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `created_by` (`created_by`),
  KEY `ix_allocation_snapshot_order` (`order_id`),
  CONSTRAINT `allocation_snapshots_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `allocation_snapshots_ibfk_2` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `allocation_snapshots`
--

LOCK TABLES `allocation_snapshots` WRITE;
/*!40000 ALTER TABLE `allocation_snapshots` DISABLE KEYS */;
INSERT INTO `allocation_snapshots` VALUES (1,49,'mock',1,'2026-08-28 09:00:00','{\"mock_case\": 1}',14,'2026-08-28 03:16:53'),(2,50,'mock',1,'2026-08-28 09:00:00','{\"mock_case\": 2}',14,'2026-08-28 03:16:53'),(3,51,'mock',1,'2026-08-28 09:00:00','{\"mock_case\": 3}',14,'2026-08-28 03:16:53'),(4,49,'mock',1,'2026-08-28 09:00:00','{\"mock_case\": 1}',14,'2026-08-28 03:16:54'),(5,50,'mock',1,'2026-08-28 09:00:00','{\"mock_case\": 2}',14,'2026-08-28 03:16:54'),(6,51,'mock',1,'2026-08-28 09:00:00','{\"mock_case\": 3}',14,'2026-08-28 03:16:54');
/*!40000 ALTER TABLE `allocation_snapshots` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `approvals`
--

DROP TABLE IF EXISTS `approvals`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `approvals` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `node_id` int NOT NULL,
  `approver_id` int NOT NULL,
  `action` varchar(20) NOT NULL,
  `comment` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `approver_id` (`approver_id`),
  KEY `ix_approvals_order_id` (`order_id`),
  CONSTRAINT `approvals_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`),
  CONSTRAINT `approvals_ibfk_2` FOREIGN KEY (`approver_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=66 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `approvals`
--

LOCK TABLES `approvals` WRITE;
/*!40000 ALTER TABLE `approvals` DISABLE KEYS */;
/*!40000 ALTER TABLE `approvals` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `audit_logs`
--

DROP TABLE IF EXISTS `audit_logs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `audit_logs` (
  `id` int NOT NULL AUTO_INCREMENT,
  `actor_id` int DEFAULT NULL,
  `action` varchar(64) NOT NULL,
  `object_type` varchar(64) NOT NULL,
  `object_id` varchar(128) NOT NULL,
  `before_value` json DEFAULT NULL,
  `after_value` json DEFAULT NULL,
  `reason` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_audit_logs_actor_id` (`actor_id`),
  KEY `ix_audit_logs_action` (`action`),
  KEY `ix_audit_logs_object_type` (`object_type`),
  KEY `ix_audit_logs_object_id` (`object_id`),
  CONSTRAINT `audit_logs_ibfk_1` FOREIGN KEY (`actor_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `audit_logs`
--

LOCK TABLES `audit_logs` WRITE;
/*!40000 ALTER TABLE `audit_logs` DISABLE KEYS */;
/*!40000 ALTER TABLE `audit_logs` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `dashboard_activity`
--

DROP TABLE IF EXISTS `dashboard_activity`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `dashboard_activity` (
  `id` int NOT NULL AUTO_INCREMENT,
  `history_id` int NOT NULL,
  `order_id` int NOT NULL,
  `from_node` int DEFAULT NULL,
  `to_node` int DEFAULT NULL,
  `action` varchar(20) NOT NULL,
  `operator_id` int DEFAULT NULL,
  `comment` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `history_id` (`history_id`),
  KEY `operator_id` (`operator_id`),
  KEY `ix_dashboard_activity_history_id` (`history_id`),
  KEY `ix_dashboard_activity_order_id` (`order_id`),
  KEY `ix_dashboard_activity_created_at` (`created_at`),
  CONSTRAINT `dashboard_activity_ibfk_1` FOREIGN KEY (`history_id`) REFERENCES `order_history` (`id`),
  CONSTRAINT `dashboard_activity_ibfk_2` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`),
  CONSTRAINT `dashboard_activity_ibfk_3` FOREIGN KEY (`operator_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=103 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `dashboard_activity`
--

LOCK TABLES `dashboard_activity` WRITE;
/*!40000 ALTER TABLE `dashboard_activity` DISABLE KEYS */;
INSERT INTO `dashboard_activity` VALUES (96,263,46,0,1,'submit',1,'??1??????','2026-08-27 09:26:34'),(97,264,46,2,2,'stage_complete',1,'????????????? ERP ??','2026-08-27 09:26:34'),(98,265,47,0,1,'submit',1,'??1??????','2026-08-27 09:26:34'),(99,266,47,2,2,'stage_complete',1,'????? ERP ????? ERP ??','2026-08-27 09:26:34'),(100,267,48,0,1,'submit',1,'??1??????','2026-08-27 09:26:34'),(101,268,48,2,3,'stage_complete',1,'ERP????????????','2026-08-27 09:26:34'),(102,269,48,2,3,'erp_approved',1,'ERP???????','2026-08-27 09:26:34');
/*!40000 ALTER TABLE `dashboard_activity` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `erp_order_links`
--

DROP TABLE IF EXISTS `erp_order_links`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `erp_order_links` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `mirror_id` int NOT NULL,
  `link_type` varchar(32) NOT NULL DEFAULT 'sales_order',
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `active_order_key` varchar(128) DEFAULT NULL,
  `active_mirror_key` varchar(128) DEFAULT NULL,
  `linked_by` int DEFAULT NULL,
  `linked_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `unlinked_by` int DEFAULT NULL,
  `unlinked_at` datetime DEFAULT NULL,
  `unlink_reason` text,
  PRIMARY KEY (`id`),
  UNIQUE KEY `active_order_key` (`active_order_key`),
  UNIQUE KEY `active_mirror_key` (`active_mirror_key`),
  KEY `linked_by` (`linked_by`),
  KEY `unlinked_by` (`unlinked_by`),
  KEY `ix_erp_order_links_order_id` (`order_id`),
  KEY `ix_erp_order_links_mirror_id` (`mirror_id`),
  CONSTRAINT `erp_order_links_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `erp_order_links_ibfk_2` FOREIGN KEY (`mirror_id`) REFERENCES `erp_order_mirrors` (`id`) ON DELETE CASCADE,
  CONSTRAINT `erp_order_links_ibfk_3` FOREIGN KEY (`linked_by`) REFERENCES `users` (`id`),
  CONSTRAINT `erp_order_links_ibfk_4` FOREIGN KEY (`unlinked_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `erp_order_links`
--

LOCK TABLES `erp_order_links` WRITE;
/*!40000 ALTER TABLE `erp_order_links` DISABLE KEYS */;
/*!40000 ALTER TABLE `erp_order_links` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `erp_order_mirrors`
--

DROP TABLE IF EXISTS `erp_order_mirrors`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `erp_order_mirrors` (
  `id` int NOT NULL AUTO_INCREMENT,
  `erp_source` varchar(32) NOT NULL DEFAULT 'kingdee',
  `erp_org_code` varchar(64) NOT NULL DEFAULT 'default',
  `bill_form_id` varchar(64) NOT NULL,
  `bill_type` varchar(64) NOT NULL,
  `erp_internal_id` varchar(128) NOT NULL,
  `bill_no` varchar(128) DEFAULT NULL,
  `customer_name` varchar(255) DEFAULT NULL,
  `product_desc` text,
  `qty` decimal(18,6) DEFAULT NULL,
  `delivery_date` datetime DEFAULT NULL,
  `erp_status` varchar(64) DEFAULT NULL,
  `document_owner_tag` varchar(128) DEFAULT NULL,
  `approval_handler_tag` varchar(128) DEFAULT NULL,
  `erp_updated_at` datetime DEFAULT NULL,
  `synced_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `payload_version` int NOT NULL DEFAULT '1',
  `raw_payload` json DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_erp_order_mirror_identity` (`erp_source`,`erp_org_code`,`bill_form_id`,`erp_internal_id`),
  KEY `ix_erp_order_mirrors_bill_no` (`bill_no`),
  KEY `ix_erp_order_mirrors_erp_status` (`erp_status`),
  KEY `ix_erp_order_mirror_sync` (`bill_type`,`erp_updated_at`,`erp_internal_id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `erp_order_mirrors`
--

LOCK TABLES `erp_order_mirrors` WRITE;
/*!40000 ALTER TABLE `erp_order_mirrors` DISABLE KEYS */;
INSERT INTO `erp_order_mirrors` VALUES (1,'simulation','local','PHASE1','erp_collaboration','phase1-demo-46','SIM-0046','????????ERP',NULL,NULL,NULL,'pending_erp_create','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}','2026-08-27 09:26:34','2026-08-27 09:26:34'),(2,'simulation','local','PHASE1','erp_collaboration','phase1-demo-47','SIM-0047','?????ERP???',NULL,NULL,NULL,'erp_approving','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}','2026-08-27 09:26:34','2026-08-27 09:26:34'),(3,'simulation','local','PHASE1','erp_collaboration','phase1-demo-48','SIM-0048','?????????',NULL,NULL,NULL,'erp_approved','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}','2026-08-27 09:26:34','2026-08-27 09:26:34');
/*!40000 ALTER TABLE `erp_order_mirrors` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `erp_pmc_document_mirrors`
--

DROP TABLE IF EXISTS `erp_pmc_document_mirrors`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `erp_pmc_document_mirrors` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int DEFAULT NULL,
  `document_type` varchar(64) NOT NULL,
  `erp_internal_id` varchar(128) NOT NULL,
  `bill_no` varchar(128) DEFAULT NULL,
  `status` varchar(64) DEFAULT NULL,
  `item_code` varchar(128) DEFAULT NULL,
  `item_name` varchar(255) DEFAULT NULL,
  `planned_qty` decimal(18,6) DEFAULT NULL,
  `completed_qty` decimal(18,6) DEFAULT NULL,
  `planned_date` date DEFAULT NULL,
  `actual_date` date DEFAULT NULL,
  `warehouse` varchar(128) DEFAULT NULL,
  `payload` json DEFAULT NULL,
  `source` varchar(32) NOT NULL DEFAULT 'mock',
  `is_mock` tinyint(1) NOT NULL DEFAULT '1',
  `data_as_of` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_pmc_document_identity` (`source`,`document_type`,`erp_internal_id`),
  KEY `ix_pmc_document_order` (`order_id`),
  KEY `ix_pmc_document_type` (`document_type`),
  KEY `ix_pmc_document_bill_no` (`bill_no`),
  KEY `ix_pmc_document_order_type` (`order_id`,`document_type`),
  CONSTRAINT `erp_pmc_document_mirrors_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `erp_pmc_document_mirrors`
--

LOCK TABLES `erp_pmc_document_mirrors` WRITE;
/*!40000 ALTER TABLE `erp_pmc_document_mirrors` DISABLE KEYS */;
INSERT INTO `erp_pmc_document_mirrors` VALUES (1,49,'plan_order','MOCK-PLN-001','MOCK-PLN-001','计划中','MAT-001','模拟物料1',10.000000,0.000000,'2026-09-02',NULL,NULL,'{\"mock_case\": 1}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(2,49,'inventory','MOCK-INV-001',NULL,'可用','MAT-001','模拟物料1',6.000000,0.000000,'2026-09-01',NULL,'模拟仓','{\"available_qty\": 4}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(3,50,'plan_order','MOCK-PLN-002','MOCK-PLN-002','计划中','MAT-002','模拟物料2',20.000000,0.000000,'2026-09-03',NULL,NULL,'{\"mock_case\": 2}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(4,50,'inventory','MOCK-INV-002',NULL,'可用','MAT-002','模拟物料2',12.000000,0.000000,'2026-09-01',NULL,'模拟仓','{\"available_qty\": 8}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(5,51,'plan_order','MOCK-PLN-003','MOCK-PLN-003','待投放','MAT-003','模拟物料3',30.000000,0.000000,'2026-09-04',NULL,NULL,'{\"mock_case\": 3}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(6,51,'inventory','MOCK-INV-003',NULL,'可用','MAT-003','模拟物料3',18.000000,0.000000,'2026-09-01',NULL,'模拟仓','{\"available_qty\": 12}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(7,51,'purchase_order','MOCK-PO-003','MOCK-PO-003','采购中','MAT-003','模拟物料3',8.000000,2.000000,'2026-09-06',NULL,NULL,'{\"supplier\": \"模拟供应商\"}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(8,51,'production_order','MOCK-MO-003','MOCK-MO-003','生产中','MAT-003','模拟物料3',10.000000,3.000000,'2026-09-09',NULL,NULL,'{\"workshop\": \"模拟车间\"}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53'),(9,51,'issue','MOCK-ISSUE-003','MOCK-ISSUE-003','待领料','MAT-003','模拟物料3',3.000000,0.000000,'2026-09-07',NULL,NULL,'{}','mock',1,'2026-08-28 03:16:53','2026-08-28 03:16:53','2026-08-28 03:16:53');
/*!40000 ALTER TABLE `erp_pmc_document_mirrors` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `erp_status_events`
--

DROP TABLE IF EXISTS `erp_status_events`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `erp_status_events` (
  `id` int NOT NULL AUTO_INCREMENT,
  `mirror_id` int NOT NULL,
  `previous_status` varchar(64) DEFAULT NULL,
  `current_status` varchar(64) NOT NULL,
  `document_owner_tag` varchar(128) DEFAULT NULL,
  `approval_handler_tag` varchar(128) DEFAULT NULL,
  `erp_event_at` datetime DEFAULT NULL,
  `observed_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `payload_version` int NOT NULL DEFAULT '1',
  `raw_payload` json DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_erp_status_events_mirror_id` (`mirror_id`),
  CONSTRAINT `erp_status_events_ibfk_1` FOREIGN KEY (`mirror_id`) REFERENCES `erp_order_mirrors` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=11 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `erp_status_events`
--

LOCK TABLES `erp_status_events` WRITE;
/*!40000 ALTER TABLE `erp_status_events` DISABLE KEYS */;
INSERT INTO `erp_status_events` VALUES (1,1,NULL,'pending_erp_create','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(2,2,NULL,'pending_erp_create','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(3,2,'pending_erp_create','candidate_found','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(4,2,'candidate_found','pending_manual_link','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(5,2,'pending_manual_link','erp_approving','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(6,3,NULL,'pending_erp_create','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(7,3,'pending_erp_create','candidate_found','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(8,3,'candidate_found','pending_manual_link','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(9,3,'pending_manual_link','erp_approving','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}'),(10,3,'erp_approving','erp_approved','1',NULL,'2026-08-27 09:26:35','2026-08-27 09:26:34',1,'{\"demo\": true, \"source\": \"phase1\"}');
/*!40000 ALTER TABLE `erp_status_events` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `inquiry_editor_sessions`
--

DROP TABLE IF EXISTS `inquiry_editor_sessions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `inquiry_editor_sessions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `file_id` int NOT NULL,
  `document_key` varchar(128) NOT NULL,
  `is_open` int NOT NULL DEFAULT '1',
  `has_unsaved_changes` int NOT NULL DEFAULT '0',
  `last_error` varchar(255) DEFAULT NULL,
  `saved_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `file_id` (`file_id`),
  KEY `ix_inquiry_editor_sessions_order_id` (`order_id`),
  KEY `ix_inquiry_editor_sessions_file_id` (`file_id`),
  CONSTRAINT `inquiry_editor_sessions_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `inquiry_editor_sessions_ibfk_2` FOREIGN KEY (`file_id`) REFERENCES `inquiry_files` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `inquiry_editor_sessions`
--

LOCK TABLES `inquiry_editor_sessions` WRITE;
/*!40000 ALTER TABLE `inquiry_editor_sessions` DISABLE KEYS */;
/*!40000 ALTER TABLE `inquiry_editor_sessions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `inquiry_file_events`
--

DROP TABLE IF EXISTS `inquiry_file_events`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `inquiry_file_events` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `file_id` int DEFAULT NULL,
  `event_type` varchar(32) NOT NULL,
  `operator_id` int NOT NULL,
  `stage_code` varchar(64) DEFAULT NULL,
  `detail` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `order_id` (`order_id`),
  KEY `file_id` (`file_id`),
  KEY `operator_id` (`operator_id`),
  CONSTRAINT `inquiry_file_events_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `inquiry_file_events_ibfk_2` FOREIGN KEY (`file_id`) REFERENCES `inquiry_files` (`id`) ON DELETE SET NULL,
  CONSTRAINT `inquiry_file_events_ibfk_3` FOREIGN KEY (`operator_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=23 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `inquiry_file_events`
--

LOCK TABLES `inquiry_file_events` WRITE;
/*!40000 ALTER TABLE `inquiry_file_events` DISABLE KEYS */;
/*!40000 ALTER TABLE `inquiry_file_events` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `inquiry_file_versions`
--

DROP TABLE IF EXISTS `inquiry_file_versions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `inquiry_file_versions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `file_id` int NOT NULL,
  `version_no` int NOT NULL,
  `relative_path` varchar(512) NOT NULL,
  `content_type` varchar(128) DEFAULT NULL,
  `size_bytes` int NOT NULL DEFAULT '0',
  `stage_code` varchar(64) NOT NULL,
  `saved_by` int NOT NULL,
  `save_source` varchar(32) NOT NULL DEFAULT 'upload',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `file_id` (`file_id`),
  KEY `saved_by` (`saved_by`),
  CONSTRAINT `inquiry_file_versions_ibfk_1` FOREIGN KEY (`file_id`) REFERENCES `inquiry_files` (`id`) ON DELETE CASCADE,
  CONSTRAINT `inquiry_file_versions_ibfk_2` FOREIGN KEY (`saved_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `inquiry_file_versions`
--

LOCK TABLES `inquiry_file_versions` WRITE;
/*!40000 ALTER TABLE `inquiry_file_versions` DISABLE KEYS */;
/*!40000 ALTER TABLE `inquiry_file_versions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `inquiry_files`
--

DROP TABLE IF EXISTS `inquiry_files`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `inquiry_files` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `original_name` varchar(255) NOT NULL,
  `uploaded_by` int NOT NULL,
  `current_version_id` int DEFAULT NULL,
  `deleted_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `current_path` varchar(512) DEFAULT NULL,
  `content_type` varchar(128) DEFAULT NULL,
  `size_bytes` int NOT NULL DEFAULT '0',
  `content_hash` varchar(64) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `order_id` (`order_id`),
  KEY `uploaded_by` (`uploaded_by`),
  CONSTRAINT `inquiry_files_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `inquiry_files_ibfk_2` FOREIGN KEY (`uploaded_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `inquiry_files`
--

LOCK TABLES `inquiry_files` WRITE;
/*!40000 ALTER TABLE `inquiry_files` DISABLE KEYS */;
/*!40000 ALTER TABLE `inquiry_files` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `level_approval_records`
--

DROP TABLE IF EXISTS `level_approval_records`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `level_approval_records` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `level_id` int NOT NULL,
  `user_id` int NOT NULL,
  `action` varchar(20) NOT NULL,
  `comment` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `user_id` (`user_id`),
  KEY `ix_level_approval_records_created_at` (`created_at`),
  KEY `ix_level_approval_records_level_id` (`level_id`),
  KEY `ix_level_approval_records_order_id` (`order_id`),
  CONSTRAINT `level_approval_records_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `level_approval_records_ibfk_2` FOREIGN KEY (`level_id`) REFERENCES `node_approval_levels` (`id`),
  CONSTRAINT `level_approval_records_ibfk_3` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=45 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `level_approval_records`
--

LOCK TABLES `level_approval_records` WRITE;
/*!40000 ALTER TABLE `level_approval_records` DISABLE KEYS */;
/*!40000 ALTER TABLE `level_approval_records` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `level_approvers`
--

DROP TABLE IF EXISTS `level_approvers`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `level_approvers` (
  `id` int NOT NULL AUTO_INCREMENT,
  `level_id` int NOT NULL,
  `user_id` int NOT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `version` int NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_level_user_version` (`level_id`,`user_id`,`version`),
  KEY `ix_level_approvers_level_id` (`level_id`),
  KEY `ix_level_approvers_user_id` (`user_id`),
  CONSTRAINT `level_approvers_ibfk_1` FOREIGN KEY (`level_id`) REFERENCES `node_approval_levels` (`id`) ON DELETE CASCADE,
  CONSTRAINT `level_approvers_ibfk_2` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=22 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `level_approvers`
--

LOCK TABLES `level_approvers` WRITE;
/*!40000 ALTER TABLE `level_approvers` DISABLE KEYS */;
INSERT INTO `level_approvers` VALUES (1,1,2,'2026-07-31 01:13:28',1),(2,2,3,'2026-07-31 01:13:28',1),(3,3,3,'2026-07-31 01:13:53',1),(4,4,2,'2026-07-31 01:14:36',1),(5,5,3,'2026-07-31 01:14:36',1),(6,6,4,'2026-07-31 01:14:36',1),(7,7,3,'2026-07-31 01:14:56',1),(8,8,3,'2026-07-31 01:15:32',1),(9,9,5,'2026-07-31 01:15:32',1),(10,10,2,'2026-07-31 01:15:55',1),(11,10,3,'2026-07-31 01:15:55',1),(12,10,4,'2026-07-31 01:15:55',1),(13,11,2,'2026-08-03 02:08:03',2),(14,11,3,'2026-08-03 02:08:03',2),(15,12,2,'2026-08-03 02:08:12',2),(16,13,3,'2026-08-03 02:08:12',2),(17,1,8,'2026-08-12 05:38:40',1),(18,14,8,'2026-08-12 05:43:41',2),(19,15,4,'2026-08-12 05:43:41',2),(20,16,4,'2026-08-12 05:48:04',2),(21,17,8,'2026-08-12 05:48:04',2);
/*!40000 ALTER TABLE `level_approvers` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `material_allocations`
--

DROP TABLE IF EXISTS `material_allocations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `material_allocations` (
  `id` int NOT NULL AUTO_INCREMENT,
  `snapshot_id` int NOT NULL,
  `order_id` int NOT NULL,
  `material_code` varchar(128) NOT NULL,
  `material_name` varchar(255) DEFAULT NULL,
  `required_qty` decimal(18,6) NOT NULL,
  `inventory_qty` decimal(18,6) NOT NULL DEFAULT '0.000000',
  `inbound_qty` decimal(18,6) NOT NULL DEFAULT '0.000000',
  `allocated_qty` decimal(18,6) NOT NULL DEFAULT '0.000000',
  `shortage_qty` decimal(18,6) NOT NULL DEFAULT '0.000000',
  `expected_arrival_date` date DEFAULT NULL,
  `manual_adjustment_qty` decimal(18,6) NOT NULL DEFAULT '0.000000',
  `adjustment_reason` text,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_material_allocation_snapshot` (`snapshot_id`),
  KEY `ix_material_allocation_order` (`order_id`),
  CONSTRAINT `material_allocations_ibfk_1` FOREIGN KEY (`snapshot_id`) REFERENCES `allocation_snapshots` (`id`) ON DELETE CASCADE,
  CONSTRAINT `material_allocations_ibfk_2` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `material_allocations`
--

LOCK TABLES `material_allocations` WRITE;
/*!40000 ALTER TABLE `material_allocations` DISABLE KEYS */;
INSERT INTO `material_allocations` VALUES (1,1,49,'MAT-001','模拟物料1',10.000000,4.000000,0.000000,4.000000,6.000000,'2026-09-06',0.000000,NULL,'2026-08-28 03:16:53','2026-08-28 03:16:53'),(2,2,50,'MAT-002','模拟物料2',20.000000,8.000000,0.000000,8.000000,12.000000,'2026-09-06',0.000000,NULL,'2026-08-28 03:16:53','2026-08-28 03:16:53'),(3,3,51,'MAT-003','模拟物料3',30.000000,12.000000,3.000000,15.000000,15.000000,'2026-09-06',0.000000,NULL,'2026-08-28 03:16:53','2026-08-28 03:16:53'),(4,4,49,'MAT-001','模拟物料1',10.000000,4.000000,0.000000,4.000000,6.000000,'2026-09-06',0.000000,NULL,'2026-08-28 03:16:54','2026-08-28 03:16:54'),(5,5,50,'MAT-002','模拟物料2',20.000000,8.000000,0.000000,8.000000,12.000000,'2026-09-06',0.000000,NULL,'2026-08-28 03:16:54','2026-08-28 03:16:54'),(6,6,51,'MAT-003','模拟物料3',30.000000,12.000000,3.000000,15.000000,15.000000,'2026-09-06',0.000000,NULL,'2026-08-28 03:16:54','2026-08-28 03:16:54');
/*!40000 ALTER TABLE `material_allocations` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `mps_plan_versions`
--

DROP TABLE IF EXISTS `mps_plan_versions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `mps_plan_versions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `plan_id` int NOT NULL,
  `version_no` int NOT NULL,
  `rows` json NOT NULL,
  `note` text,
  `source` varchar(32) NOT NULL DEFAULT 'mock',
  `is_mock` tinyint(1) NOT NULL DEFAULT '1',
  `data_as_of` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_by` int DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_mps_plan_version` (`plan_id`,`version_no`),
  KEY `created_by` (`created_by`),
  KEY `ix_mps_version_plan` (`plan_id`),
  CONSTRAINT `mps_plan_versions_ibfk_1` FOREIGN KEY (`plan_id`) REFERENCES `mps_plans` (`id`) ON DELETE CASCADE,
  CONSTRAINT `mps_plan_versions_ibfk_2` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `mps_plan_versions`
--

LOCK TABLES `mps_plan_versions` WRITE;
/*!40000 ALTER TABLE `mps_plan_versions` DISABLE KEYS */;
INSERT INTO `mps_plan_versions` VALUES (1,1,1,'[{\"qty\": 10, \"date\": \"2026-09-02\", \"workshop\": \"模拟车间\", \"item_code\": \"MAT-001\"}]','模拟初始排产','mock',1,'2026-08-28 09:00:00',15,'2026-08-28 03:16:53'),(2,2,1,'[{\"qty\": 20, \"date\": \"2026-09-03\", \"workshop\": \"模拟车间\", \"item_code\": \"MAT-002\"}]','模拟初始排产','mock',1,'2026-08-28 09:00:00',15,'2026-08-28 03:16:53'),(3,3,1,'[{\"qty\": 30, \"date\": \"2026-09-04\", \"workshop\": \"模拟车间\", \"item_code\": \"MAT-003\"}]','模拟初始排产','mock',1,'2026-08-28 09:00:00',15,'2026-08-28 03:16:53');
/*!40000 ALTER TABLE `mps_plan_versions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `mps_plans`
--

DROP TABLE IF EXISTS `mps_plans`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `mps_plans` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `product_name` varchar(255) DEFAULT NULL,
  `current_version_no` int NOT NULL DEFAULT '0',
  `status` varchar(32) NOT NULL DEFAULT 'draft',
  `data_as_of` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `order_id` (`order_id`),
  KEY `ix_mps_plan_order` (`order_id`),
  CONSTRAINT `mps_plans_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `mps_plans`
--

LOCK TABLES `mps_plans` WRITE;
/*!40000 ALTER TABLE `mps_plans` DISABLE KEYS */;
INSERT INTO `mps_plans` VALUES (1,49,'模拟设备A',1,'draft','2026-08-28 09:00:00','2026-08-28 03:16:53','2026-08-28 03:16:53'),(2,50,'模拟设备B',1,'draft','2026-08-28 09:00:00','2026-08-28 03:16:53','2026-08-28 03:16:53'),(3,51,'模拟设备C',1,'draft','2026-08-28 09:00:00','2026-08-28 03:16:53','2026-08-28 03:16:53');
/*!40000 ALTER TABLE `mps_plans` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `node_approval_levels`
--

DROP TABLE IF EXISTS `node_approval_levels`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `node_approval_levels` (
  `id` int NOT NULL AUTO_INCREMENT,
  `node_id` int NOT NULL,
  `level_order` int NOT NULL,
  `name` varchar(64) NOT NULL DEFAULT '',
  `approval_mode` varchar(20) NOT NULL DEFAULT 'parallel',
  `required_count` int NOT NULL DEFAULT '1',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `version` int NOT NULL DEFAULT '1',
  `is_active` int NOT NULL DEFAULT '1',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_node_level_order_version` (`node_id`,`level_order`,`version`),
  KEY `ix_node_approval_levels_node_id` (`node_id`),
  KEY `ix_node_level_order_version` (`node_id`,`level_order`,`version`),
  KEY `ix_node_active` (`node_id`,`level_order`,`is_active`)
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `node_approval_levels`
--

LOCK TABLES `node_approval_levels` WRITE;
/*!40000 ALTER TABLE `node_approval_levels` DISABLE KEYS */;
INSERT INTO `node_approval_levels` VALUES (1,1,1,'1级','sequential',1,'2026-07-31 01:13:28','2026-08-12 05:43:41',1,0),(2,1,2,'2级','sequential',1,'2026-07-31 01:13:28','2026-08-12 05:43:41',1,0),(3,2,1,'1级','sequential',1,'2026-07-31 01:13:53','2026-08-12 05:48:04',1,0),(4,3,1,'1级','sequential',1,'2026-07-31 01:14:36','2026-08-03 02:08:12',1,0),(5,3,2,'二级','sequential',1,'2026-07-31 01:14:36','2026-08-03 02:08:12',1,0),(6,3,3,'三级','sequential',1,'2026-07-31 01:14:36','2026-08-03 02:08:12',1,0),(7,4,1,'1级','sequential',1,'2026-07-31 01:14:56','2026-07-31 01:14:56',1,1),(8,5,1,'一级','sequential',1,'2026-07-31 01:15:32','2026-07-31 01:15:32',1,1),(9,5,2,'老板','sequential',1,'2026-07-31 01:15:32','2026-07-31 01:15:32',1,1),(10,6,1,'财务','parallel',3,'2026-07-31 01:15:55','2026-08-03 02:08:03',1,0),(11,6,1,'财务','parallel',2,'2026-08-03 02:08:03','2026-08-03 02:08:03',2,1),(12,3,1,'1级','sequential',1,'2026-08-03 02:08:12','2026-08-03 02:08:12',2,1),(13,3,2,'二级','sequential',1,'2026-08-03 02:08:12','2026-08-03 02:08:12',2,1),(14,1,1,'业务','sequential',1,'2026-08-12 05:43:41','2026-08-12 05:43:41',2,1),(15,1,2,'财务','sequential',1,'2026-08-12 05:43:41','2026-08-12 05:43:41',2,1),(16,2,1,'财务','sequential',1,'2026-08-12 05:48:04','2026-08-12 05:48:04',2,1),(17,2,2,'业务','sequential',1,'2026-08-12 05:48:04','2026-08-12 05:48:04',2,1);
/*!40000 ALTER TABLE `node_approval_levels` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `node_transitions`
--

DROP TABLE IF EXISTS `node_transitions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `node_transitions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `from_node` int NOT NULL,
  `to_node` int NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `from_node` (`from_node`,`to_node`)
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `node_transitions`
--

LOCK TABLES `node_transitions` WRITE;
/*!40000 ALTER TABLE `node_transitions` DISABLE KEYS */;
INSERT INTO `node_transitions` VALUES (1,1,2),(8,1,3),(9,1,4),(10,1,5),(11,1,6),(3,2,3),(12,2,4),(13,2,5),(14,2,6),(4,3,4),(15,3,5),(16,3,6),(5,4,5),(17,4,6),(7,5,6);
/*!40000 ALTER TABLE `node_transitions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `notification_outbox`
--

DROP TABLE IF EXISTS `notification_outbox`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `notification_outbox` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `touser` varchar(256) NOT NULL,
  `msg_type` varchar(32) DEFAULT 'textcard',
  `content` text,
  `status` varchar(16) DEFAULT 'pending',
  `retry_count` int DEFAULT '0',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_notification_outbox_order_id` (`order_id`),
  CONSTRAINT `notification_outbox_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `notification_outbox`
--

LOCK TABLES `notification_outbox` WRITE;
/*!40000 ALTER TABLE `notification_outbox` DISABLE KEYS */;
/*!40000 ALTER TABLE `notification_outbox` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_archives`
--

DROP TABLE IF EXISTS `order_archives`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_archives` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `archive_version` int NOT NULL,
  `relative_path` varchar(512) NOT NULL,
  `archived_by` int NOT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `order_id` (`order_id`),
  KEY `archived_by` (`archived_by`),
  CONSTRAINT `order_archives_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `order_archives_ibfk_2` FOREIGN KEY (`archived_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_archives`
--

LOCK TABLES `order_archives` WRITE;
/*!40000 ALTER TABLE `order_archives` DISABLE KEYS */;
/*!40000 ALTER TABLE `order_archives` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_current_levels`
--

DROP TABLE IF EXISTS `order_current_levels`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_current_levels` (
  `order_id` int NOT NULL,
  `node_id` int NOT NULL,
  `current_level_id` int NOT NULL,
  `level_status` varchar(20) NOT NULL DEFAULT 'in_progress',
  `approved_count` int NOT NULL DEFAULT '0',
  `last_action_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `reject_target` varchar(32) DEFAULT NULL,
  `original_level_id` int DEFAULT NULL,
  `original_node_id` int DEFAULT NULL,
  `level_version` int NOT NULL DEFAULT '1',
  PRIMARY KEY (`order_id`),
  KEY `current_level_id` (`current_level_id`),
  KEY `original_level_id` (`original_level_id`),
  CONSTRAINT `order_current_levels_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `order_current_levels_ibfk_2` FOREIGN KEY (`current_level_id`) REFERENCES `node_approval_levels` (`id`),
  CONSTRAINT `order_current_levels_ibfk_3` FOREIGN KEY (`original_level_id`) REFERENCES `node_approval_levels` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_current_levels`
--

LOCK TABLES `order_current_levels` WRITE;
/*!40000 ALTER TABLE `order_current_levels` DISABLE KEYS */;
/*!40000 ALTER TABLE `order_current_levels` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_history`
--

DROP TABLE IF EXISTS `order_history`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_history` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `from_node` int DEFAULT NULL,
  `to_node` int DEFAULT NULL,
  `action` varchar(20) NOT NULL,
  `operator_id` int DEFAULT NULL,
  `comment` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `from_stage_code` varchar(64) DEFAULT NULL,
  `to_stage_code` varchar(64) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `operator_id` (`operator_id`),
  KEY `ix_order_history_order_id` (`order_id`),
  CONSTRAINT `order_history_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`),
  CONSTRAINT `order_history_ibfk_2` FOREIGN KEY (`operator_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=270 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_history`
--

LOCK TABLES `order_history` WRITE;
/*!40000 ALTER TABLE `order_history` DISABLE KEYS */;
INSERT INTO `order_history` VALUES (263,46,0,1,'submit',1,'??1??????','2026-08-27 09:26:34','inquiry_start','bom_supplement'),(264,46,2,2,'stage_complete',1,'????????????? ERP ??','2026-08-27 09:26:34','rd_material_confirm','erp_order'),(265,47,0,1,'submit',1,'??1??????','2026-08-27 09:26:34','inquiry_start','bom_supplement'),(266,47,2,2,'stage_complete',1,'????? ERP ????? ERP ??','2026-08-27 09:26:34','rd_material_confirm','erp_order'),(267,48,0,1,'submit',1,'??1??????','2026-08-27 09:26:34','inquiry_start','bom_supplement'),(268,48,2,3,'stage_complete',1,'ERP????????????','2026-08-27 09:26:34','rd_material_confirm','order_review'),(269,48,2,3,'erp_approved',1,'ERP???????','2026-08-27 09:26:34','erp_order','order_review');
/*!40000 ALTER TABLE `order_history` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_reviews`
--

DROP TABLE IF EXISTS `order_reviews`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_reviews` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `template_version_id` int NOT NULL,
  `template_snapshot` json NOT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'draft',
  `values` json NOT NULL,
  `revision` int NOT NULL DEFAULT '1',
  `submitted_at` datetime DEFAULT NULL,
  `confirmed_by` int DEFAULT NULL,
  `confirmed_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_order_review_order` (`order_id`),
  KEY `template_version_id` (`template_version_id`),
  KEY `confirmed_by` (`confirmed_by`),
  KEY `ix_order_reviews_status` (`status`),
  CONSTRAINT `order_reviews_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `order_reviews_ibfk_2` FOREIGN KEY (`template_version_id`) REFERENCES `review_template_versions` (`id`),
  CONSTRAINT `order_reviews_ibfk_3` FOREIGN KEY (`confirmed_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_reviews`
--

LOCK TABLES `order_reviews` WRITE;
/*!40000 ALTER TABLE `order_reviews` DISABLE KEYS */;
/*!40000 ALTER TABLE `order_reviews` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `order_stage_assignees`
--

DROP TABLE IF EXISTS `order_stage_assignees`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `order_stage_assignees` (
  `id` int NOT NULL AUTO_INCREMENT,
  `stage_code` varchar(64) NOT NULL,
  `user_id` int NOT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_stage_assignee` (`stage_code`,`user_id`),
  KEY `ix_order_stage_assignees_stage_code` (`stage_code`),
  KEY `ix_order_stage_assignees_user_id` (`user_id`),
  CONSTRAINT `order_stage_assignees_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=33 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_stage_assignees`
--

LOCK TABLES `order_stage_assignees` WRITE;
/*!40000 ALTER TABLE `order_stage_assignees` DISABLE KEYS */;
INSERT INTO `order_stage_assignees` VALUES (15,'inquiry_start',2,'2026-08-12 01:42:13'),(18,'drawing_email_upload',2,'2026-08-12 01:43:38'),(21,'project_form_supplement',3,'2026-08-12 01:44:18'),(22,'project_form_submit',2,'2026-08-12 01:44:18'),(23,'contract_upload',2,'2026-08-12 08:14:18'),(26,'rd_material_confirm',2,'2026-08-13 01:50:14'),(27,'bom_supplement',2,'2026-08-13 01:50:33'),(28,'bom_supplement',3,'2026-08-13 01:50:33'),(29,'final_price_confirm',2,'2026-08-13 01:50:34'),(30,'final_price_confirm',8,'2026-08-13 01:50:34'),(31,'drawing_confirm',2,'2026-08-13 01:50:39'),(32,'drawing_confirm',3,'2026-08-13 01:50:39');
/*!40000 ALTER TABLE `order_stage_assignees` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `orders`
--

DROP TABLE IF EXISTS `orders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `orders` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_no` varchar(32) NOT NULL,
  `customer_name` varchar(128) NOT NULL,
  `product_desc` text,
  `amount` float DEFAULT '0',
  `delivery_date` datetime DEFAULT NULL,
  `current_node_id` int NOT NULL DEFAULT '1',
  `status` varchar(20) DEFAULT 'pending',
  `version` int DEFAULT '1',
  `created_by` int DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `inquiry_no` varchar(64) DEFAULT NULL,
  `project_no` varchar(64) DEFAULT NULL,
  `current_stage_code` varchar(64) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_orders_order_no` (`order_no`),
  UNIQUE KEY `ix_orders_inquiry_no` (`inquiry_no`),
  KEY `created_by` (`created_by`),
  KEY `ix_orders_current_stage_code` (`current_stage_code`),
  CONSTRAINT `orders_ibfk_1` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=52 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `orders`
--

LOCK TABLES `orders` WRITE;
/*!40000 ALTER TABLE `orders` DISABLE KEYS */;
INSERT INTO `orders` VALUES (46,'DEMO-P1-ERP-001','????????ERP','??1 ERP??????',12800,NULL,2,'pending',10,1,'2026-08-27 09:26:34','2026-08-27 09:26:34','DEMO-P1-001',NULL,'erp_order'),(47,'DEMO-P1-ERP-002','?????ERP???','??1 ERP??????',12800,NULL,2,'pending',10,1,'2026-08-27 09:26:34','2026-08-27 09:26:34','DEMO-P1-002',NULL,'erp_order'),(48,'DEMO-P1-REVIEW-001','?????????','??1 ERP??????',12800,NULL,3,'pending',10,1,'2026-08-27 09:26:34','2026-08-27 09:26:34','DEMO-P1-003',NULL,'order_review'),(49,'MOCK-PMC-001','模拟客户A','模拟设备A',10000,'2026-09-16 00:00:00',3,'pending',1,1,'2026-08-28 03:16:53','2026-08-28 03:16:53','MOCK-INQ-001','MOCK-PRJ-001','order_review'),(50,'MOCK-PMC-002','模拟客户B','模拟设备B',20000,'2026-09-17 00:00:00',2,'pending',1,1,'2026-08-28 03:16:53','2026-08-28 03:16:53','MOCK-INQ-002','MOCK-PRJ-002','erp_order'),(51,'MOCK-PMC-003','模拟客户C','模拟设备C',30000,'2026-09-18 00:00:00',3,'pending',1,1,'2026-08-28 03:16:53','2026-08-28 03:16:53','MOCK-INQ-003','MOCK-PRJ-003','order_review');
/*!40000 ALTER TABLE `orders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `pmc_order_statuses`
--

DROP TABLE IF EXISTS `pmc_order_statuses`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pmc_order_statuses` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `erp_phase` varchar(64) DEFAULT NULL,
  `review_phase` varchar(64) DEFAULT NULL,
  `mrp_task_generated_at` datetime DEFAULT NULL,
  `mrp_task_generation_key` varchar(256) DEFAULT NULL,
  `data_stale_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `erp_change_pending` tinyint(1) NOT NULL DEFAULT '0',
  `erp_change_detected_at` datetime DEFAULT NULL,
  `erp_change_fields` json DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `order_id` (`order_id`),
  UNIQUE KEY `mrp_task_generation_key` (`mrp_task_generation_key`),
  KEY `ix_pmc_order_statuses_order_id` (`order_id`),
  CONSTRAINT `pmc_order_statuses_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `pmc_order_statuses`
--

LOCK TABLES `pmc_order_statuses` WRITE;
/*!40000 ALTER TABLE `pmc_order_statuses` DISABLE KEYS */;
INSERT INTO `pmc_order_statuses` VALUES (1,46,'pending_erp_create','pending_review',NULL,NULL,NULL,'2026-08-27 09:26:34','2026-08-27 09:26:34',0,NULL,NULL),(2,47,'erp_approving','pending_review',NULL,NULL,NULL,'2026-08-27 09:26:34','2026-08-27 09:26:34',0,NULL,NULL),(3,48,'erp_approved','pending_review',NULL,NULL,NULL,'2026-08-27 09:26:34','2026-08-27 09:26:34',0,NULL,NULL),(4,49,'erp_approved','pending_review',NULL,NULL,'2026-08-28 09:00:00','2026-08-28 03:16:53','2026-08-28 03:16:53',0,NULL,NULL),(5,50,'erp_approving','pending_review',NULL,NULL,'2026-08-28 09:00:00','2026-08-28 03:16:53','2026-08-28 03:16:53',0,NULL,NULL),(6,51,'erp_approved','review_approved',NULL,NULL,'2026-08-28 09:00:00','2026-08-28 03:16:53','2026-08-28 03:16:53',0,NULL,NULL);
/*!40000 ALTER TABLE `pmc_order_statuses` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `pmc_reminders`
--

DROP TABLE IF EXISTS `pmc_reminders`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `pmc_reminders` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int DEFAULT NULL,
  `workflow_task_id` int DEFAULT NULL,
  `reminder_type` varchar(64) NOT NULL,
  `recipient_role` varchar(32) NOT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'pending',
  `due_date` date DEFAULT NULL,
  `message` text NOT NULL,
  `business_key` varchar(256) NOT NULL,
  `source` varchar(32) NOT NULL DEFAULT 'mock',
  `is_mock` tinyint(1) NOT NULL DEFAULT '1',
  `data_as_of` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `completed_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `business_key` (`business_key`),
  KEY `ix_pmc_reminder_order` (`order_id`),
  KEY `ix_pmc_reminder_task` (`workflow_task_id`),
  KEY `ix_pmc_reminder_type` (`reminder_type`),
  KEY `ix_pmc_reminder_status` (`status`),
  CONSTRAINT `pmc_reminders_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `pmc_reminders_ibfk_2` FOREIGN KEY (`workflow_task_id`) REFERENCES `workflow_tasks` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `pmc_reminders`
--

LOCK TABLES `pmc_reminders` WRITE;
/*!40000 ALTER TABLE `pmc_reminders` DISABLE KEYS */;
INSERT INTO `pmc_reminders` VALUES (1,49,NULL,'review','pmc','pending','2026-09-05','待PMC评审确认','mock:MOCK-PMC-001:review','mock',1,'2026-08-28 09:00:00',NULL,'2026-08-28 03:16:53'),(2,50,NULL,'erp_approval','pmc','pending','2026-09-05','待ERP审批','mock:MOCK-PMC-002:erp_approval','mock',1,'2026-08-28 09:00:00',NULL,'2026-08-28 03:16:53'),(3,51,NULL,'mrp','mc','pending','2026-09-05','待MC在金蝶执行MRP','mock:MOCK-PMC-003:mrp','mock',1,'2026-08-28 09:00:00',NULL,'2026-08-28 03:16:53'),(4,51,NULL,'shortage','pmc','pending','2026-09-05','存在物料缺料','mock:MOCK-PMC-003:shortage','mock',1,'2026-08-28 09:00:00',NULL,'2026-08-28 03:16:53'),(5,51,NULL,'release','mc','pending','2026-09-05','待投放计划订单','mock:MOCK-PMC-003:release','mock',1,'2026-08-28 09:00:00',NULL,'2026-08-28 03:16:53'),(6,51,NULL,'issue','mc','pending','2026-09-05','待领料','mock:MOCK-PMC-003:issue','mock',1,'2026-08-28 09:00:00',NULL,'2026-08-28 03:16:53');
/*!40000 ALTER TABLE `pmc_reminders` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `review_fields`
--

DROP TABLE IF EXISTS `review_fields`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `review_fields` (
  `id` int NOT NULL AUTO_INCREMENT,
  `section_id` int NOT NULL,
  `code` varchar(64) NOT NULL,
  `label` varchar(128) NOT NULL,
  `field_type` varchar(32) NOT NULL DEFAULT 'text',
  `required` tinyint(1) NOT NULL DEFAULT '0',
  `auto_fill_source` varchar(64) DEFAULT NULL,
  `options` json DEFAULT NULL,
  `validation` json DEFAULT NULL,
  `sort_order` int NOT NULL DEFAULT '0',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_review_field_code` (`section_id`,`code`),
  CONSTRAINT `review_fields_ibfk_1` FOREIGN KEY (`section_id`) REFERENCES `review_sections` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `review_fields`
--

LOCK TABLES `review_fields` WRITE;
/*!40000 ALTER TABLE `review_fields` DISABLE KEYS */;
/*!40000 ALTER TABLE `review_fields` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `review_sections`
--

DROP TABLE IF EXISTS `review_sections`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `review_sections` (
  `id` int NOT NULL AUTO_INCREMENT,
  `template_version_id` int NOT NULL,
  `code` varchar(64) NOT NULL,
  `name` varchar(128) NOT NULL,
  `dept_role` varchar(32) NOT NULL,
  `sort_order` int NOT NULL DEFAULT '0',
  `due_days` int NOT NULL DEFAULT '2',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_review_section_code` (`template_version_id`,`code`),
  CONSTRAINT `review_sections_ibfk_1` FOREIGN KEY (`template_version_id`) REFERENCES `review_template_versions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `review_sections`
--

LOCK TABLES `review_sections` WRITE;
/*!40000 ALTER TABLE `review_sections` DISABLE KEYS */;
/*!40000 ALTER TABLE `review_sections` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `review_submissions`
--

DROP TABLE IF EXISTS `review_submissions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `review_submissions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `task_id` int NOT NULL,
  `review_id` int NOT NULL,
  `section_id` int NOT NULL,
  `submitted_by` int NOT NULL,
  `payload` json NOT NULL,
  `revision` int NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `task_id` (`task_id`),
  KEY `review_id` (`review_id`),
  KEY `section_id` (`section_id`),
  KEY `submitted_by` (`submitted_by`),
  CONSTRAINT `review_submissions_ibfk_1` FOREIGN KEY (`task_id`) REFERENCES `review_tasks` (`id`) ON DELETE CASCADE,
  CONSTRAINT `review_submissions_ibfk_2` FOREIGN KEY (`review_id`) REFERENCES `order_reviews` (`id`) ON DELETE CASCADE,
  CONSTRAINT `review_submissions_ibfk_3` FOREIGN KEY (`section_id`) REFERENCES `review_sections` (`id`),
  CONSTRAINT `review_submissions_ibfk_4` FOREIGN KEY (`submitted_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `review_submissions`
--

LOCK TABLES `review_submissions` WRITE;
/*!40000 ALTER TABLE `review_submissions` DISABLE KEYS */;
/*!40000 ALTER TABLE `review_submissions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `review_tasks`
--

DROP TABLE IF EXISTS `review_tasks`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `review_tasks` (
  `id` int NOT NULL AUTO_INCREMENT,
  `review_id` int NOT NULL,
  `section_id` int NOT NULL,
  `dept_role` varchar(32) NOT NULL,
  `assignee_id` int NOT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'pending',
  `values` json NOT NULL,
  `revision` int NOT NULL DEFAULT '1',
  `due_date` datetime DEFAULT NULL,
  `return_reason` text,
  `submitted_at` datetime DEFAULT NULL,
  `locked_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_review_task_section` (`review_id`,`section_id`),
  KEY `section_id` (`section_id`),
  KEY `assignee_id` (`assignee_id`),
  KEY `ix_review_tasks_status` (`status`),
  CONSTRAINT `review_tasks_ibfk_1` FOREIGN KEY (`review_id`) REFERENCES `order_reviews` (`id`) ON DELETE CASCADE,
  CONSTRAINT `review_tasks_ibfk_2` FOREIGN KEY (`section_id`) REFERENCES `review_sections` (`id`),
  CONSTRAINT `review_tasks_ibfk_3` FOREIGN KEY (`assignee_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `review_tasks`
--

LOCK TABLES `review_tasks` WRITE;
/*!40000 ALTER TABLE `review_tasks` DISABLE KEYS */;
/*!40000 ALTER TABLE `review_tasks` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `review_template_versions`
--

DROP TABLE IF EXISTS `review_template_versions`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `review_template_versions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `template_id` int NOT NULL,
  `version_no` int NOT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'draft',
  `snapshot` json NOT NULL,
  `created_by` int DEFAULT NULL,
  `published_by` int DEFAULT NULL,
  `published_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_review_template_version` (`template_id`,`version_no`),
  KEY `created_by` (`created_by`),
  KEY `published_by` (`published_by`),
  CONSTRAINT `review_template_versions_ibfk_1` FOREIGN KEY (`template_id`) REFERENCES `review_templates` (`id`) ON DELETE CASCADE,
  CONSTRAINT `review_template_versions_ibfk_2` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`),
  CONSTRAINT `review_template_versions_ibfk_3` FOREIGN KEY (`published_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `review_template_versions`
--

LOCK TABLES `review_template_versions` WRITE;
/*!40000 ALTER TABLE `review_template_versions` DISABLE KEYS */;
/*!40000 ALTER TABLE `review_template_versions` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `review_templates`
--

DROP TABLE IF EXISTS `review_templates`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `review_templates` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(128) NOT NULL,
  `description` text,
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `created_by` int DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `created_by` (`created_by`),
  CONSTRAINT `review_templates_ibfk_1` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `review_templates`
--

LOCK TABLES `review_templates` WRITE;
/*!40000 ALTER TABLE `review_templates` DISABLE KEYS */;
/*!40000 ALTER TABLE `review_templates` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `sync_cursors`
--

DROP TABLE IF EXISTS `sync_cursors`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sync_cursors` (
  `id` int NOT NULL AUTO_INCREMENT,
  `job_type` varchar(64) NOT NULL,
  `scope_key` varchar(128) NOT NULL,
  `watermark_at` datetime DEFAULT NULL,
  `tie_breaker_id` varchar(128) DEFAULT NULL,
  `overlap_seconds` int NOT NULL DEFAULT '300',
  `last_success_at` datetime DEFAULT NULL,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_sync_cursor_scope` (`job_type`,`scope_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `sync_cursors`
--

LOCK TABLES `sync_cursors` WRITE;
/*!40000 ALTER TABLE `sync_cursors` DISABLE KEYS */;
/*!40000 ALTER TABLE `sync_cursors` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `sync_errors`
--

DROP TABLE IF EXISTS `sync_errors`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sync_errors` (
  `id` int NOT NULL AUTO_INCREMENT,
  `job_type` varchar(64) NOT NULL,
  `scope_key` varchar(128) NOT NULL,
  `mirror_id` int DEFAULT NULL,
  `error_code` varchar(64) DEFAULT NULL,
  `error_message` text NOT NULL,
  `sanitized_payload` json DEFAULT NULL,
  `retry_count` int NOT NULL DEFAULT '0',
  `resolved_at` datetime DEFAULT NULL,
  `resolved_by` int DEFAULT NULL,
  `resolution_note` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `mirror_id` (`mirror_id`),
  KEY `resolved_by` (`resolved_by`),
  KEY `ix_sync_errors_job_type` (`job_type`),
  KEY `ix_sync_errors_scope_key` (`scope_key`),
  CONSTRAINT `sync_errors_ibfk_1` FOREIGN KEY (`mirror_id`) REFERENCES `erp_order_mirrors` (`id`) ON DELETE SET NULL,
  CONSTRAINT `sync_errors_ibfk_2` FOREIGN KEY (`resolved_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `sync_errors`
--

LOCK TABLES `sync_errors` WRITE;
/*!40000 ALTER TABLE `sync_errors` DISABLE KEYS */;
/*!40000 ALTER TABLE `sync_errors` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `sync_jobs`
--

DROP TABLE IF EXISTS `sync_jobs`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sync_jobs` (
  `id` int NOT NULL AUTO_INCREMENT,
  `job_type` varchar(64) NOT NULL,
  `scope_key` varchar(128) NOT NULL,
  `lease_owner` varchar(128) DEFAULT NULL,
  `lease_until` datetime DEFAULT NULL,
  `started_at` datetime DEFAULT NULL,
  `finished_at` datetime DEFAULT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'pending',
  `stats` json DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `active_lease_key` varchar(256) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_sync_jobs_active_lease_key` (`active_lease_key`),
  KEY `ix_sync_jobs_job_type` (`job_type`),
  KEY `ix_sync_jobs_scope_key` (`scope_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `sync_jobs`
--

LOCK TABLES `sync_jobs` WRITE;
/*!40000 ALTER TABLE `sync_jobs` DISABLE KEYS */;
/*!40000 ALTER TABLE `sync_jobs` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `user_biz_roles`
--

DROP TABLE IF EXISTS `user_biz_roles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `user_biz_roles` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `biz_role` varchar(32) NOT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_user_biz_role` (`user_id`,`biz_role`),
  KEY `ix_user_biz_roles_user_id` (`user_id`),
  CONSTRAINT `user_biz_roles_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `user_biz_roles`
--

LOCK TABLES `user_biz_roles` WRITE;
/*!40000 ALTER TABLE `user_biz_roles` DISABLE KEYS */;
INSERT INTO `user_biz_roles` VALUES (1,14,'pmc','2026-08-28 03:16:53'),(2,15,'pc','2026-08-28 03:16:53'),(3,16,'mc','2026-08-28 03:16:53');
/*!40000 ALTER TABLE `user_biz_roles` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `user_erp_identities`
--

DROP TABLE IF EXISTS `user_erp_identities`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `user_erp_identities` (
  `id` int NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `erp_source` varchar(32) NOT NULL DEFAULT 'kingdee',
  `erp_org_code` varchar(64) NOT NULL DEFAULT 'default',
  `erp_user_tag` varchar(128) NOT NULL,
  `erp_user_name` varchar(128) DEFAULT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'mapped_unverified',
  `is_active` tinyint(1) NOT NULL DEFAULT '1',
  `active_identity_key` varchar(256) DEFAULT NULL,
  `verified_at` datetime DEFAULT NULL,
  `verified_by` int DEFAULT NULL,
  `disabled_at` datetime DEFAULT NULL,
  `disabled_by` int DEFAULT NULL,
  `disable_reason` text,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `active_identity_key` (`active_identity_key`),
  KEY `verified_by` (`verified_by`),
  KEY `disabled_by` (`disabled_by`),
  KEY `ix_user_erp_identities_user_id` (`user_id`),
  CONSTRAINT `user_erp_identities_ibfk_1` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `user_erp_identities_ibfk_2` FOREIGN KEY (`verified_by`) REFERENCES `users` (`id`),
  CONSTRAINT `user_erp_identities_ibfk_3` FOREIGN KEY (`disabled_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `user_erp_identities`
--

LOCK TABLES `user_erp_identities` WRITE;
/*!40000 ALTER TABLE `user_erp_identities` DISABLE KEYS */;
/*!40000 ALTER TABLE `user_erp_identities` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `users`
--

DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `users` (
  `id` int NOT NULL AUTO_INCREMENT,
  `wecom_userid` varchar(64) NOT NULL,
  `display_name` varchar(64) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` varchar(20) DEFAULT 'viewer',
  `is_active` tinyint(1) DEFAULT '1',
  `wecom_status` int DEFAULT '1',
  `wecom_synced_at` datetime DEFAULT NULL,
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  `can_create_orders` tinyint(1) NOT NULL DEFAULT '0',
  `admin_level` varchar(20) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_users_wecom_userid` (`wecom_userid`)
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

LOCK TABLES `users` WRITE;
/*!40000 ALTER TABLE `users` DISABLE KEYS */;
INSERT INTO `users` VALUES (1,'admin','管理员','$2b$12$jLg6UNx8cHcMc69GDX135OV/it49lqoECZa9/rIDhxW27QghH4yVy','manager',1,1,NULL,'2026-07-24 07:52:58',0,NULL),(2,'yz','业助','$2b$12$wzz/iJg5Kzm7R6a5LMncgecYUA1sOeke/MmeSO6.xAE7AcL7fZZwO','user',1,1,NULL,'2026-07-27 02:18:36',1,NULL),(3,'yf','研发','$2b$12$E3SPgG/b8vMSzQCAN3TBV.x2ynaooyAL6.uZFmnXUnsOvf72t8bhy','user',1,1,NULL,'2026-07-27 02:18:36',0,NULL),(4,'cw','财务','$2b$12$.b1q2jye8A8jsA9pkVnGfuLHUQHU09MQmELX3PMdtZvjDKweHrZ2i','user',1,1,NULL,'2026-07-27 02:18:36',0,NULL),(5,'boss','老板','$2b$12$rijYsFam8iQbX6r6fJI3ZOji2gWfpGX0.8tzoS0sknvd4dtYnV2La','user',1,1,NULL,'2026-07-27 02:18:36',0,NULL),(6,'mc','MC','$2b$12$9K/IQ4FOi9ypt0OD/qUGAu2X2BydTv1hGMkB/JurWYyxvJbi9xvBS','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(7,'pc','PC','$2b$12$G9Lvl78wlmQElBE6d9UFD.nDntSs4lWGc/9Z2VFRgIIAwb8s8dVcC','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(8,'ywzg','业务主管','$2b$12$AXV4ucZBJUAzscSJnNEIpe4FpjqaF57N0RsczYiB/mYuuMFOkVNXu','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(9,'gczg','工程主管','$2b$12$kFWdQ2n00zqEFlds20H/kuxig.hvZwpriOxNmxDixv9lOaPdG0nKS','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(10,'gyzg','工艺主管','$2b$12$xPhLaxbXZquxeHbedTMKfegwK.fXr95MgSE2wlrWkaVJWRuFlwk9a','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(11,'zczg','资材主管','$2b$12$Q/R7me/74eeekBcb64k3sOmbuD83KPmtD5OYJ/4YGZOqo4OhZYkK2','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(12,'cgzg','采购主管','$2b$12$gyxR6IpXUvxhUJ4mjRG3ou.Fp2q9fiTFGvFruTSmK0FNnUr20Es1O','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(13,'pzzg','品质主管','$2b$12$6MSU9ZF6NR2zZyAxZL5/qeeth.1VpTd/0fVKfNlg9X0VFF3ZKcrNu','user',1,1,NULL,'2026-08-12 01:05:36',1,NULL),(14,'mock-pmc','模拟PMC','$2b$12$g6NBLtQB4Ce2TlRrQrGiLOks9QMNn0blxRef547eZZ1NgkwlSeJxa','user',1,1,NULL,'2026-08-28 03:16:53',0,NULL),(15,'mock-pc','模拟PC','','user',1,1,NULL,'2026-08-28 03:16:53',0,NULL),(16,'mock-mc','模拟MC','','user',1,1,NULL,'2026-08-28 03:16:53',0,NULL),(17,'developer_admin','??????','$2b$12$t/wmkO61mXWub6SlRXyF0eZdt4clyzcl5TkwmJqaOvVqf0P6n/27y','developer_admin',1,1,NULL,'2026-08-31 00:57:44',0,NULL);
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `workflow_tasks`
--

DROP TABLE IF EXISTS `workflow_tasks`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `workflow_tasks` (
  `id` int NOT NULL AUTO_INCREMENT,
  `order_id` int NOT NULL,
  `task_type` varchar(64) NOT NULL,
  `assignee_id` int DEFAULT NULL,
  `status` varchar(32) NOT NULL DEFAULT 'pending',
  `source` varchar(64) NOT NULL DEFAULT 'system',
  `business_key` varchar(255) NOT NULL,
  `due_date` datetime DEFAULT NULL,
  `completed_at` datetime DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_workflow_task_order_type` (`order_id`,`task_type`),
  UNIQUE KEY `uq_workflow_task_business_key` (`business_key`),
  KEY `assignee_id` (`assignee_id`),
  KEY `ix_workflow_tasks_status` (`status`),
  CONSTRAINT `workflow_tasks_ibfk_1` FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`) ON DELETE CASCADE,
  CONSTRAINT `workflow_tasks_ibfk_2` FOREIGN KEY (`assignee_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `workflow_tasks`
--

LOCK TABLES `workflow_tasks` WRITE;
/*!40000 ALTER TABLE `workflow_tasks` DISABLE KEYS */;
INSERT INTO `workflow_tasks` VALUES (1,51,'mrp',16,'pending','phase4_mock','order:51:mrp',NULL,NULL,'2026-08-28 03:16:53');
/*!40000 ALTER TABLE `workflow_tasks` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping routines for database 'damo'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-09-02  6:20:16
