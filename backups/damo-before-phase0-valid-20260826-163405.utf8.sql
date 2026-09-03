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
INSERT INTO `alembic_version` VALUES ('011');
/*!40000 ALTER TABLE `alembic_version` ENABLE KEYS */;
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
) ENGINE=InnoDB AUTO_INCREMENT=96 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `dashboard_activity`
--

LOCK TABLES `dashboard_activity` WRITE;
/*!40000 ALTER TABLE `dashboard_activity` DISABLE KEYS */;
/*!40000 ALTER TABLE `dashboard_activity` ENABLE KEYS */;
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
) ENGINE=InnoDB AUTO_INCREMENT=263 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `order_history`
--

LOCK TABLES `order_history` WRITE;
/*!40000 ALTER TABLE `order_history` DISABLE KEYS */;
/*!40000 ALTER TABLE `order_history` ENABLE KEYS */;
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
) ENGINE=InnoDB AUTO_INCREMENT=46 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `orders`
--

LOCK TABLES `orders` WRITE;
/*!40000 ALTER TABLE `orders` DISABLE KEYS */;
/*!40000 ALTER TABLE `orders` ENABLE KEYS */;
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
  PRIMARY KEY (`id`),
  UNIQUE KEY `ix_users_wecom_userid` (`wecom_userid`)
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

LOCK TABLES `users` WRITE;
/*!40000 ALTER TABLE `users` DISABLE KEYS */;
INSERT INTO `users` VALUES (1,'admin','管理员','$2b$12$jLg6UNx8cHcMc69GDX135OV/it49lqoECZa9/rIDhxW27QghH4yVy','admin',1,1,NULL,'2026-07-24 07:52:58',0),(2,'yz','业助','$2b$12$wzz/iJg5Kzm7R6a5LMncgecYUA1sOeke/MmeSO6.xAE7AcL7fZZwO','approver',1,1,NULL,'2026-07-27 02:18:36',1),(3,'yf','研发','$2b$12$E3SPgG/b8vMSzQCAN3TBV.x2ynaooyAL6.uZFmnXUnsOvf72t8bhy','approver',1,1,NULL,'2026-07-27 02:18:36',0),(4,'cw','财务','$2b$12$.b1q2jye8A8jsA9pkVnGfuLHUQHU09MQmELX3PMdtZvjDKweHrZ2i','approver',1,1,NULL,'2026-07-27 02:18:36',0),(5,'boss','老板','$2b$12$rijYsFam8iQbX6r6fJI3ZOji2gWfpGX0.8tzoS0sknvd4dtYnV2La','viewer',1,1,NULL,'2026-07-27 02:18:36',0),(6,'mc','MC','$2b$12$9K/IQ4FOi9ypt0OD/qUGAu2X2BydTv1hGMkB/JurWYyxvJbi9xvBS','approver',1,1,NULL,'2026-08-12 01:05:36',1),(7,'pc','PC','$2b$12$G9Lvl78wlmQElBE6d9UFD.nDntSs4lWGc/9Z2VFRgIIAwb8s8dVcC','approver',1,1,NULL,'2026-08-12 01:05:36',1),(8,'ywzg','业务主管','$2b$12$AXV4ucZBJUAzscSJnNEIpe4FpjqaF57N0RsczYiB/mYuuMFOkVNXu','approver',1,1,NULL,'2026-08-12 01:05:36',1),(9,'gczg','工程主管','$2b$12$kFWdQ2n00zqEFlds20H/kuxig.hvZwpriOxNmxDixv9lOaPdG0nKS','approver',1,1,NULL,'2026-08-12 01:05:36',1),(10,'gyzg','工艺主管','$2b$12$xPhLaxbXZquxeHbedTMKfegwK.fXr95MgSE2wlrWkaVJWRuFlwk9a','approver',1,1,NULL,'2026-08-12 01:05:36',1),(11,'zczg','资材主管','$2b$12$Q/R7me/74eeekBcb64k3sOmbuD83KPmtD5OYJ/4YGZOqo4OhZYkK2','approver',1,1,NULL,'2026-08-12 01:05:36',1),(12,'cgzg','采购主管','$2b$12$gyxR6IpXUvxhUJ4mjRG3ou.Fp2q9fiTFGvFruTSmK0FNnUr20Es1O','approver',1,1,NULL,'2026-08-12 01:05:36',1),(13,'pzzg','品质主管','$2b$12$6MSU9ZF6NR2zZyAxZL5/qeeth.1VpTd/0fVKfNlg9X0VFF3ZKcrNu','approver',1,1,NULL,'2026-08-12 01:05:36',1);
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping events for database 'damo'
--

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

-- Dump completed on 2026-08-26  8:34:05
